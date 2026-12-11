package com.example.personal_finance_manager.dto.auth;

public record AuthResponse(
        Long id,
        String email,
        String currencyCode
) {}