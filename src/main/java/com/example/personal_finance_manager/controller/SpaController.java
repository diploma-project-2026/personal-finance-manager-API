package com.example.personal_finance_manager.controller;

import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;

@Controller
public class SpaController {

    @GetMapping({
            "/transactions",
            "/record",
            "/receipts",
            "/budgets",
            "/goals",
            "/categories",
            "/settings"
    })
    public String forward() {
        return "forward:/index.html";
    }
}