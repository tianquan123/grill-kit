package com.example.order.service;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderServiceTest {

    @Test
    void appliesPercentDiscount() {
        OrderService service = new OrderService(null);
        assertEquals(90L, service.discount(100L, 10));
    }
}
