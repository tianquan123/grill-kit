package com.example.order.model;

public record Order(Long id, Long userId, String status, long amount, String productCode) {
}
