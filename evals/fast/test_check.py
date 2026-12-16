#!/usr/bin/env python3
"""Tests for spring-boot-conventions/check.py."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
CHECK = ROOT / "spring-boot-conventions" / "check.py"


class CheckTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        self.git("init", "-q")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def git(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", "-C", str(self.repo), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        )

    def write(self, rel: str, text: str) -> None:
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def commit_base(self) -> None:
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=eval",
            "-c",
            "user.email=eval@local",
            "commit",
            "-qm",
            "base",
        )

    def run_check(self) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                str(CHECK),
                "--root",
                str(self.repo),
                "--base",
                "HEAD",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

    def test_new_file_reports_mechanical_warnings(self) -> None:
        self.write("README.md", "base\n")
        self.commit_base()
        self.write(
            "src/main/java/com/example/OrderService.java",
            "\n".join(
                [
                    "package com.example.order;",
                    "import java.time.LocalDateTime;",
                    "public class OrderService {",
                    "    @Autowired",
                    "    private OrderMapper orderMapper;",
                    "    public void pay() {",
                    "        LocalDateTime now = LocalDateTime.now();",
                    '        log.info("支付成功 token={}", token);',
                    '        log.info("拒绝密码={}", password);',
                    "    }",
                    "}",
                ]
            ),
        )
        proc = self.run_check()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for rule in ("time-now", "field-autowired", "log-sensitive", "log-flow"):
            self.assertIn(f"[{rule}]", proc.stdout)
        self.assertIn("OrderService.java:7 [time-now]", proc.stdout)

    def test_modified_file_only_checks_added_lines(self) -> None:
        self.write(
            "src/main/java/com/example/OldService.java",
            "\n".join(
                [
                    "package com.example.order;",
                    "import java.time.LocalDate;",
                    "public class OldService {",
                    "    void oldMethod() {",
                    "        LocalDate old = LocalDate.now();",
                    "    }",
                    "}",
                ]
            ),
        )
        self.commit_base()
        self.write(
            "src/main/java/com/example/OldService.java",
            "\n".join(
                [
                    "package com.example.order;",
                    "import java.time.LocalDate;",
                    "public class OldService {",
                    "    void oldMethod() {",
                    "        LocalDate old = LocalDate.now();",
                    "        LocalDate added = LocalDate.now();",
                    "    }",
                    "}",
                ]
            ),
        )
        proc = self.run_check()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("OldService.java:6 [time-now]", proc.stdout)
        self.assertNotIn("OldService.java:5 [time-now]", proc.stdout)

    def test_logs_are_single_line_and_ignore_comments(self) -> None:
        self.write("README.md", "base\n")
        self.commit_base()
        self.write(
            "src/main/java/com/example/LogService.java",
            "\n".join(
                [
                    "package com.example.order;",
                    "public class LogService {",
                    "    void f() {",
                    "        // LocalDateTime.now() in a comment is ignored",
                    "        log.info(",
                    '            "拒绝 playerId={}, reason={}",',
                    "            playerId, 13800138000);",
                    '        String s = "password";',
                    "    }",
                    "}",
                ]
            ),
        )
        proc = self.run_check()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("[log-multiline]", proc.stdout)
        self.assertIn("[log-sensitive]", proc.stdout)
        self.assertNotIn("[time-now]", proc.stdout)

    def test_converter_naming_and_sql_rules(self) -> None:
        self.write("README.md", "base\n")
        self.commit_base()
        self.write(
            "src/main/java/com/example/OrderConverter.java",
            "\n".join(
                [
                    "package com.example.order;",
                    "@Component",
                    "public class OrderConverter {",
                    "    public String convert(String s) { return s; }",
                    "}",
                ]
            ),
        )
        self.write(
            "src/main/java/com/example/OrderManager.java",
            "package com.example.order;\npublic class OrderManager {}\n",
        )
        self.write(
            "src/main/java/com/example/mapper/OrderMapper.java",
            "\n".join(
                [
                    "package com.example.order.mapper;",
                    "public interface OrderMapper {",
                    '    @Select("select * from orders where id = ${id}")',
                    "    Order find(Long id);",
                    "}",
                ]
            ),
        )
        proc = self.run_check()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for rule in (
            "converter-bean",
            "converter-interface",
            "naming-suffix",
            "sql-dollar",
        ):
            self.assertIn(f"[{rule}]", proc.stdout)

    def test_nested_call_in_argument_warns(self) -> None:
        self.write("README.md", "base\n")
        self.commit_base()
        self.write(
            "src/main/java/com/example/PayService.java",
            "\n".join(
                [
                    "package com.example.order;",
                    "public class PayService {",
                    "    void pay(Long id) {",
                    "        orderValidator.validatePayable(orderQueryService.requireById(id), 100);",
                    "        Product p = Product.of(productService.getProduct(id));",
                    '        log.info("order={}", orderService.getOrder(id));',
                    "        Long orderId = orderService.getOrder(id);",
                    "        orderValidator.validatePayable(orderId, 100);",
                    "    }",
                    "}",
                ]
            ),
        )
        proc = self.run_check()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.count("[nested-call]"), 2, proc.stdout)
        self.assertIn("PayService.java:4 [nested-call]", proc.stdout)
        self.assertIn("PayService.java:5 [nested-call]", proc.stdout)
        self.assertIn("requireById", proc.stdout)
        self.assertIn("getProduct", proc.stdout)

    def test_more_than_three_parameters_warns(self) -> None:
        self.write("README.md", "base\n")
        self.commit_base()
        self.write(
            "src/main/java/com/example/OrderService.java",
            "\n".join(
                [
                    "package com.example.order;",
                    "public class OrderService {",
                    "    public void create(String a, String b, String c, String d) {",
                    "    }",
                    "    void update(Long id,",
                    '                  @RequestParam(name = "status", required = false) String status,',
                    "                  java.util.Map<String, Long> meta, boolean force) {",
                    "    }",
                    "    public void ok(String a, String b, String c) {",
                    "    }",
                    "    public OrderService(String a, String b, String c, String d) {",
                    "    }",
                    "}",
                ]
            ),
        )
        proc = self.run_check()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.count("[param-count]"), 2, proc.stdout)
        self.assertIn("create()", proc.stdout)
        self.assertIn("update()", proc.stdout)
        self.assertNotIn("ok()", proc.stdout)
        self.assertNotIn("OrderService()", proc.stdout)

    def test_record_class_warns(self) -> None:
        self.write("README.md", "base\n")
        self.commit_base()
        self.write(
            "src/main/java/com/example/Refund.java",
            "\n".join(
                [
                    "package com.example.order;",
                    "// record Commented(Long id) {}",
                    "public record Refund(Long id, Long orderId, long amount) {",
                    "}",
                ]
            ),
        )
        proc = self.run_check()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Refund.java:3 [record-class]", proc.stdout)
        self.assertEqual(proc.stdout.count("[record-class]"), 1, proc.stdout)

    def test_test_bans_and_build_skip_tests(self) -> None:
        self.write("README.md", "base\n")
        self.write("pom.xml", "<project>\n</project>\n")
        self.commit_base()
        self.write("pom.xml", "<project>\n  <skipTests>true</skipTests>\n</project>\n")
        self.write(
            "src/test/java/com/example/OrderTest.java",
            "\n".join(
                [
                    "package com.example.order;",
                    "@SpringBootTest",
                    "class OrderTest {",
                    "    @Disabled",
                    '    @SuppressWarnings("x")',
                    "    void a() {",
                    "        mockStatic(Foo.class);",
                    "        assertTrue(true);",
                    "    }",
                    "}",
                ]
            ),
        )
        proc = self.run_check()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for rule in (
            "build-skip-tests",
            "test-context",
            "test-disabled",
            "test-suppress",
            "test-mockstatic",
            "assert-true-true",
        ):
            self.assertIn(f"[{rule}]", proc.stdout)

    def test_clean_change_has_no_warnings(self) -> None:
        self.write("README.md", "base\n")
        self.commit_base()
        self.write(
            "src/main/java/com/example/CleanService.java",
            "\n".join(
                [
                    "package com.example.order;",
                    "public class CleanService {",
                    "    public String detail(Long id) {",
                    "        return orderMapper.selectById(id);",
                    "    }",
                    "}",
                ]
            ),
        )
        self.write(
            "src/main/java/com/example/CleanConverter.java",
            "\n".join(
                [
                    "package com.example.order;",
                    "public interface CleanConverter {",
                    "    static String convert(String s) { return s; }",
                    "}",
                ]
            ),
        )
        proc = self.run_check()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("0 warnings", proc.stdout)
        self.assertNotIn("WARNING", proc.stdout)


if __name__ == "__main__":
    unittest.main()
