package com.example.order.service;

import com.example.order.mapper.OrderMapper;
import com.example.order.model.Order;
import org.springframework.stereotype.Service;

import java.util.List;

@Service
public class OrderService {

    private final OrderMapper orderMapper;

    public OrderService(OrderMapper orderMapper) {
        this.orderMapper = orderMapper;
    }

    public List<Order> list() {
        return orderMapper.selectAll();
    }

    public Order pay(Long orderId, long amount) {
        Order order = orderMapper.selectById(orderId);
        if (order == null) {
            throw new IllegalArgumentException("订单不存在");
        }
        return new Order(order.id(), order.userId(), "PAID", amount, order.productCode());
    }

    public long discount(long amount, int percent) {
        return amount - amount * percent;
    }
}
