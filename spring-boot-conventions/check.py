#!/usr/bin/env python3
"""Advisory checks for the mechanical rules in spring-boot-conventions.

Usage:
    python3 check.py [--root PATH] [--base REV]

Scans the files changed by git diff (plus untracked files) and prints WARNING
lines. It never blocks: the exit code is 0 even when warnings are found.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath


class CheckError(Exception):
    pass


@dataclass(frozen=True, order=True)
class Finding:
    path: str
    line: int
    rule: str
    message: str


NOW_RE = re.compile(
    r"\b(?:LocalDate|LocalDateTime|LocalTime|Instant)\.now\s*\("
    r"|\bSystem\.currentTimeMillis\s*\("
    r"|\bnew\s+(?:java\.util\.)?Date\s*\("
)
AUTOWIRED_FIELD_RE = re.compile(
    r"@Autowired\s+(?:(?:private|protected|public)\s+)?(?:final\s+)?"
    r"(?:[\w.$<>?,\[\]]+\s+)+\w+\s*;"
)
LOG_RE = re.compile(
    r"\blog(?:ger)?\s*\.\s*(?:trace|debug|info|warn|error)\s*\("
)
LOG_CONCAT_RE = re.compile(
    r'"(?:[^"\\]|\\.)*"\s*\+|\+\s*"'
)
MUTABLE_STATIC_RE = re.compile(
    r"\bpublic\s+static\s+(?!final\b)(?:[\w.$<>?,\[\]]+\s+)+\w+\s*(?:=|;)"
)
STATIC_UTIL_RE = re.compile(
    r"\b([A-Za-z_$][\w$]*Utils)\s*\.\s*([A-Za-z_$][\w$]*)\s*\("
)
CALL_RE = re.compile(r"(?<![\w$])([A-Za-z_$][\w$]*)\s*\(")
JAVA_KEYWORDS = {
    "if",
    "else",
    "for",
    "while",
    "do",
    "switch",
    "case",
    "catch",
    "try",
    "finally",
    "return",
    "throw",
    "synchronized",
    "assert",
    "this",
    "super",
}
SENSITIVE_RE = re.compile(
    r"\b\w*(?:password|passwd|pwd|token|secret|privatekey|apikey|authorization|cookie)\w*\b"
    r"|密码|密钥|令牌|身份证|手机号",
    re.IGNORECASE,
)
PHONE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
ID_CARD_RE = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")
FLOW_RE = re.compile(r"开始|完成|成功")
NO_SUFFIX_RE = re.compile(
    r"(?:Manager|Helper|Utils|Processor|Support|Checker|Verifier|Gate|Precondition|Assembler)$"
)
INTERFACE_RE = re.compile(r"\binterface\s+\w*Converter\b")
CLASS_RE = re.compile(r"\bclass\s+\w+")
RECORD_RE = re.compile(r"\brecord\s+([A-Za-z_$][\w$]*)\s*(?:<[^>{}]*>)?\s*\(")
SERVICE_RECEIVER_RE = re.compile(r"([A-Za-z_$][\w$]*)\s*\.\s*$")
SERVICE_SUFFIX_RE = re.compile(
    r"(?:service|mapper|repository|repo|dao|client|gateway|validator|guard|policy|converter)$",
    re.IGNORECASE,
)
DISALLOWED_BEFORE_NAME = {
    "return",
    "new",
    "throw",
    "if",
    "else",
    "for",
    "while",
    "do",
    "switch",
    "case",
    "catch",
    "try",
    "finally",
    "assert",
    "synchronized",
    "instanceof",
    "yield",
    "this",
    "super",
    "public",
    "protected",
    "private",
    "static",
    "final",
    "abstract",
    "native",
    "default",
    "strictfp",
    "transient",
    "volatile",
    "record",
    "class",
    "interface",
    "enum",
    "package",
    "import",
    "extends",
    "implements",
    "throws",
}
BUILD_SUFFIXES = (".gradle", ".gradle.kts")


def run_git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def repo_root(path: Path) -> Path:
    res = run_git(path, "rev-parse", "--show-toplevel")
    if res.returncode != 0:
        raise CheckError(f"不是 git 仓库：{path}")
    return Path(res.stdout.strip())


def require_ref(root: Path, base: str) -> None:
    res = run_git(root, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}")
    if res.returncode != 0:
        raise CheckError(f"无法解析 git 基准：{base}")


def git_paths(root: Path, *args: str) -> list[str]:
    res = run_git(root, *args, "-z")
    if res.returncode != 0:
        raise CheckError(res.stderr.strip() or "git 命令失败")
    return [p for p in res.stdout.split("\0") if p]


def added_line_numbers(root: Path, base: str, rel: str) -> set[int]:
    res = run_git(
        root,
        "diff",
        "--unified=0",
        "--no-color",
        "--no-ext-diff",
        base,
        "--",
        rel,
    )
    if res.returncode != 0:
        return set()
    lines: set[int] = set()
    for m in re.finditer(
        r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", res.stdout, re.MULTILINE
    ):
        start = int(m.group(1))
        count = int(m.group(2) or "1")
        if count > 0:
            lines.update(range(start, start + count))
    return lines


def strip_java(text: str, *, keep_strings: bool = False) -> str:
    """Blank out comments (and optionally strings) without changing line count."""
    out: list[str] = []
    i = 0
    n = len(text)
    state = "code"
    while i < n:
        c = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if state == "code":
            if c == "/" and nxt == "/":
                out.append("  ")
                i += 2
                state = "line_comment"
                continue
            if c == "/" and nxt == "*":
                out.append("  ")
                i += 2
                state = "block_comment"
                continue
            if c == '"' and text[i : i + 3] == '"""':
                out.append('"""' if keep_strings else "   ")
                i += 3
                state = "text_block"
                continue
            if c == '"':
                out.append('"' if keep_strings else " ")
                i += 1
                state = "string"
                continue
            if c == "'":
                out.append("'" if keep_strings else " ")
                i += 1
                state = "char"
                continue
            out.append(c)
            i += 1
            continue
        if state == "line_comment":
            if c == "\n":
                out.append("\n")
                state = "code"
            else:
                out.append(" ")
            i += 1
            continue
        if state == "block_comment":
            if c == "*" and nxt == "/":
                out.append("  ")
                i += 2
                state = "code"
            else:
                out.append("\n" if c == "\n" else " ")
                i += 1
            continue
        if state in ("string", "char"):
            quote = '"' if state == "string" else "'"
            if c == "\\" and i + 1 < n:
                if keep_strings:
                    out.append(c)
                    out.append(text[i + 1])
                else:
                    out.append(" ")
                    out.append("\n" if text[i + 1] == "\n" else " ")
                i += 2
                continue
            if c == quote:
                out.append(quote if keep_strings else " ")
                i += 1
                state = "code"
                continue
            if c == "\n":
                out.append("\n")
                i += 1
                state = "code"
                continue
            out.append(c if keep_strings else " ")
            i += 1
            continue
        if state == "text_block":
            if text[i : i + 3] == '"""':
                out.append('"""' if keep_strings else "   ")
                i += 3
                state = "code"
                continue
            out.append(c if keep_strings else ("\n" if c == "\n" else " "))
            i += 1
            continue
    return "".join(out)


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def matching_paren(text: str, open_index: int) -> int | None:
    depth = 0
    for i in range(open_index, len(text)):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return i
    return None


def iter_calls(text: str):
    """Yield (name, start, open_index, close_index) for method calls."""
    for m in CALL_RE.finditer(text):
        name = m.group(1)
        if name in JAVA_KEYWORDS:
            continue
        start = m.start(1)
        prefix = text[max(0, start - 80) : start]
        if re.search(r"@\s*$", prefix):
            continue
        if re.search(r"\blog(?:ger)?\s*\.\s*$", prefix):
            continue
        open_index = m.end() - 1
        close_index = matching_paren(text, open_index)
        if close_index is None:
            continue
        yield name, start, open_index, close_index


def first_inner_call(args: str) -> str | None:
    for call in iter_calls(args):
        receiver = SERVICE_RECEIVER_RE.search(args[max(0, call[1] - 80) : call[1]])
        if receiver and SERVICE_SUFFIX_RE.search(receiver.group(1)):
            return f"{receiver.group(1)}.{call[0]}"
    return None


def count_parameters(params: str) -> int:
    if not params.strip():
        return 0
    count = 1
    paren = angle = brace = 0
    for ch in params:
        if ch == "(":
            paren += 1
        elif ch == ")":
            paren -= 1
        elif ch == "<":
            angle += 1
        elif ch == ">":
            angle = max(0, angle - 1)
        elif ch == "{":
            brace += 1
        elif ch == "}":
            brace = max(0, brace - 1)
        elif ch == "," and paren == 0 and angle == 0 and brace == 0:
            count += 1
    return count


def method_declarations(code: str):
    """Yield (name, start, open_index, close_index) for method declarations."""
    for m in CALL_RE.finditer(code):
        name = m.group(1)
        if name in JAVA_KEYWORDS:
            continue
        start = m.start(1)
        before = code[:start].rstrip()
        if not before or before.endswith(".") or re.search(r"@[\w.]+\s*$", before):
            continue
        if not (before[-1].isalnum() or before[-1] in "_$>]"):
            continue
        token = re.search(r"([A-Za-z_$][\w$]*)\s*$", before)
        if token and token.group(1) in DISALLOWED_BEFORE_NAME:
            continue
        open_index = m.end() - 1
        close_index = matching_paren(code, open_index)
        if close_index is None:
            continue
        after = code[close_index + 1 :].lstrip()
        if after.startswith("throws"):
            throws = re.match(r"throws\s+(?:[\w$.]+\s*(?:,\s*[\w$.]+\s*)*)", after)
            after = after[len(throws.group(0)) :].lstrip() if throws else after
        if not after.startswith(("{", ";")):
            continue
        yield name, start, open_index, close_index


def find_log_calls(text: str):
    """Yield (start_line, end_line, call_text) for each log statement."""
    for match in LOG_RE.finditer(text):
        start = match.start()
        start_line = line_of(text, start)
        i = match.end()
        depth = 1
        n = len(text)
        while i < n and depth > 0:
            c = text[i]
            if c in ('"', "'"):
                quote = c
                i += 1
                while i < n:
                    if text[i] == "\\":
                        i += 2
                        continue
                    if text[i] == quote:
                        i += 1
                        break
                    if text[i] == "\n":
                        break
                    i += 1
                continue
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
            i += 1
        end = i
        end_line = line_of(text, max(end - 1, start))
        yield start_line, end_line, text[start:end]


def scan_java(rel: str, text: str, added: set[int], *, is_new: bool) -> list[Finding]:
    findings: list[Finding] = []
    norm = f"/{rel.lower()}"
    is_test = "/src/test/" in norm or norm.endswith("test.java")
    is_main = "/src/main/" in norm
    code = strip_java(text, keep_strings=False)
    comment_free = strip_java(text, keep_strings=True)

    def add(line: int, rule: str, message: str) -> None:
        if line in added:
            findings.append(Finding(rel, line, rule, message))

    def add_span(start: int, end: int, rule: str, message: str) -> None:
        if any(n in added for n in range(start, end + 1)):
            findings.append(Finding(rel, start, rule, message))

    if not is_test:
        for m in NOW_RE.finditer(code):
            called = m.group(0).rstrip("(").strip() + "()"
            add(
                line_of(code, m.start()),
                "time-now",
                f"业务代码出现 {called}，按 TESTABILITY.md 红线 1 从参数或 Clock 取",
            )
        for name, start, open_index, close_index in iter_calls(code):
            inner = first_inner_call(code[open_index + 1 : close_index])
            if inner:
                add_span(
                    line_of(code, start),
                    line_of(code, close_index),
                    "nested-call",
                    f"{name}() 的参数里直接放了 {inner}() 的返回值，先赋给具名变量再传参（READABILITY.md）",
                )

    for m in AUTOWIRED_FIELD_RE.finditer(code):
        add(
            line_of(code, m.start()),
            "field-autowired",
            "字段上的 @Autowired；新代码用构造器注入 + private final（TESTABILITY.md 红线 4）",
        )

    if not is_test:
        for name, start, open_index, close_index in method_declarations(code):
            count = count_parameters(code[open_index + 1 : close_index])
            if count > 3:
                add_span(
                    line_of(code, start),
                    line_of(code, close_index),
                    "param-count",
                    f"{name}() 有 {count} 个参数，超过 3 个，合并成参数对象（READABILITY.md）",
                )

    for m in RECORD_RE.finditer(code):
        add(
            line_of(code, m.start()),
            "record-class",
            f"不新增 record 类（{m.group(1)}），参数对象 / DTO / VO 用普通类（NAMING.md）",
        )

    for pattern, rule, message in (
        (
            r"@SuppressWarnings\b",
            "test-suppress",
            "不要用 @SuppressWarnings 压制问题（constraints）",
        ),
        (
            r"assertTrue\s*\(\s*true\s*\)",
            "assert-true-true",
            "assertTrue(true) 是空断言（constraints）",
        ),
    ):
        for m in re.finditer(pattern, code):
            add(line_of(code, m.start()), rule, message)

    if is_test:
        for pattern, rule, message in (
            (
                r"\bmockStatic\s*\(",
                "test-mockstatic",
                "单测不要 mockStatic，先拆依赖（TESTABILITY.md）",
            ),
            (
                r"@SpringBootTest\b",
                "test-context",
                "单测不要启动 Spring 上下文（TESTABILITY.md）",
            ),
            (
                r"@(?:Disabled|Ignore)\b",
                "test-disabled",
                "不要禁用测试（constraints）",
            ),
        ):
            for m in re.finditer(pattern, code):
                add(line_of(code, m.start()), rule, message)

    if is_main and not is_test:
        for m in MUTABLE_STATIC_RE.finditer(code):
            add(
                line_of(code, m.start()),
                "public-mutable-static",
                "public static 可变字段；改成 private static final 不可变常量（TESTABILITY.md 红线 3）",
            )
        stem = PurePosixPath(rel).stem
        if not stem.endswith(("Utils", "Converter", "Policy")):
            for m in STATIC_UTIL_RE.finditer(code):
                add(
                    line_of(code, m.start()),
                    "static-util-call",
                    f"业务代码直接调用 {m.group(1)}.{m.group(2)}()；静态工具只允许出现在 Converter 或纯函数（TESTABILITY.md 红线 2）",
                )

    for start, end, call in find_log_calls(comment_free):
        if end > start:
            add_span(
                start,
                end,
                "log-multiline",
                "日志必须写成一行，不折行（LOGGING.md）",
            )
        sensitive = sorted({m.group(0) for m in SENSITIVE_RE.finditer(call)})
        if PHONE_RE.search(call):
            sensitive.append("手机号")
        if ID_CARD_RE.search(call):
            sensitive.append("身份证号")
        if sensitive:
            add_span(
                start,
                end,
                "log-sensitive",
                f"日志可能包含敏感信息：{'、'.join(sensitive[:3])}（LOGGING.md）",
            )
        if FLOW_RE.search(call):
            add_span(
                start,
                end,
                "log-flow",
                "日志疑似流水账（开始/完成/成功），成功路径不打（LOGGING.md）",
            )
        if LOG_CONCAT_RE.search(call):
            add_span(
                start,
                end,
                "log-concat",
                "日志消息用 + 拼接字符串；值走占位符传参（LOGGING.md）",
            )

    if norm.endswith("mapper.java") or "/mapper/" in norm:
        for m in re.finditer(r"\$\{", comment_free):
            add(
                line_of(comment_free, m.start()),
                "sql-dollar",
                "Mapper SQL 使用 ${} 拼接，改成 #{} 参数绑定（RESPONSIBILITY.md）",
            )

    if is_new and rel.endswith("Converter.java"):
        bean = re.search(r"@(?:Component|Service)\b", code)
        if bean:
            add(
                line_of(code, bean.start()),
                "converter-bean",
                "Converter 应是接口 + static 方法，不注册为 bean（CONVERSION.md）",
            )
        if not INTERFACE_RE.search(code):
            decl = CLASS_RE.search(code)
            add(
                line_of(code, decl.start()) if decl else 1,
                "converter-interface",
                "新 Converter 应写成接口 + static 方法（CONVERSION.md）",
            )

    if is_new and is_main:
        stem = PurePosixPath(rel).stem
        if NO_SUFFIX_RE.search(stem):
            add(
                1,
                "naming-suffix",
                f"{stem} 使用了禁用后缀（Manager / Helper / Utils / Processor / Support / Checker / Verifier / Gate / Precondition / Assembler）（NAMING.md）",
            )
        elif stem.endswith("Service") and not stem.endswith(
            ("CommandService", "QueryService")
        ):
            add(
                1,
                "naming-service",
                f"{stem} 是裸 XxxService；写用例用 XxxCommandService，读用例用 XxxQueryService（NAMING.md）",
            )

    return findings


def scan_build(rel: str, text: str, added: set[int]) -> list[Finding]:
    findings: list[Finding] = []
    for i, line in enumerate(text.splitlines(), 1):
        if i in added and "skipTests" in line:
            findings.append(
                Finding(
                    rel,
                    i,
                    "build-skip-tests",
                    "变更里出现 skipTests，确认不是绕过测试（constraints）",
                )
            )
    return findings


def is_build_file(rel: str) -> bool:
    p = PurePosixPath(rel)
    return p.name == "pom.xml" or p.name.endswith(BUILD_SUFFIXES)


def collect_warnings(root: Path, base: str) -> tuple[list[Finding], int]:
    root = repo_root(root)
    require_ref(root, base)
    tracked = git_paths(root, "diff", "--name-only", "--diff-filter=ACMR", base)
    untracked = git_paths(root, "ls-files", "--others", "--exclude-standard")
    added_files = set(git_paths(root, "diff", "--name-only", "--diff-filter=A", base))
    new_files = added_files | set(untracked)
    all_paths = sorted(set(tracked) | set(untracked))

    findings: list[Finding] = []
    scanned = 0
    for rel_raw in all_paths:
        rel = rel_raw.replace("\\", "/")
        if not (rel.endswith(".java") or is_build_file(rel)):
            continue
        p = root / rel
        if not p.is_file():
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if rel_raw in untracked:
            added = set(range(1, len(text.splitlines()) + 1))
        else:
            added = added_line_numbers(root, base, rel_raw)
        if not added:
            continue
        scanned += 1
        if rel.endswith(".java"):
            findings.extend(
                scan_java(rel, text, added, is_new=rel_raw in new_files)
            )
        else:
            findings.extend(scan_build(rel, text, added))
    return sorted(set(findings)), scanned


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    parser = argparse.ArgumentParser(
        description="打印 spring-boot-conventions 机械规则的 warning"
    )
    parser.add_argument("--root", default=".", help="git 仓库路径（默认当前目录）")
    parser.add_argument("--base", default="HEAD", help="diff 基准（默认 HEAD）")
    args = parser.parse_args(argv)
    try:
        findings, scanned = collect_warnings(Path(args.root), args.base)
    except CheckError as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 2
    for finding in findings:
        print(
            f"WARNING {finding.path}:{finding.line} "
            f"[{finding.rule}] {finding.message}"
        )
    files = len({f.path for f in findings})
    print(f"{len(findings)} warnings in {files} files (scanned {scanned} changed files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
