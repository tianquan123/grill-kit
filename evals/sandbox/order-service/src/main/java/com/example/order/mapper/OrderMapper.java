package com.example.order.mapper;

import com.example.order.model.Order;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Select;

import java.util.List;

@Mapper
public interface OrderMapper {

    @Select("select id, user_id, status, amount, product_code from orders where id = #{id}")
    Order selectById(Long id);

    @Select("select id, user_id, status, amount, product_code from orders")
    List<Order> selectAll();
}
