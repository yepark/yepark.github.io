package com.example.nplusone;

import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.ManyToOne;

// 카테고리를 실제로 쓸 때 읽는다.
@Entity
public class LazyTodo {

    @Id
    @GeneratedValue
    private Long id;

    private String title;

    @ManyToOne(fetch = FetchType.LAZY)
    private Category category;

    protected LazyTodo() {
    }

    public LazyTodo(String title, Category category) {
        this.title = title;
        this.category = category;
    }

    public String getTitle() { return title; }
    public Category getCategory() { return category; }
}
