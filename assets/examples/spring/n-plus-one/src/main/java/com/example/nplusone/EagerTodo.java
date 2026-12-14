package com.example.nplusone;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.ManyToOne;

// 기본 매핑. 카테고리를 즉시 읽는다.
@Entity
public class EagerTodo {

    @Id
    @GeneratedValue
    private Long id;

    private String title;

    @ManyToOne
    private Category category;

    protected EagerTodo() {
    }

    public EagerTodo(String title, Category category) {
        this.title = title;
        this.category = category;
    }

    public String getTitle() { return title; }
    public Category getCategory() { return category; }
}
