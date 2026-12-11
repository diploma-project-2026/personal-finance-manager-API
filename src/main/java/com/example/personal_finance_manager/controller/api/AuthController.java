package com.example.personal_finance_manager.controller.api;

import com.example.personal_finance_manager.dto.auth.AuthResponse;
import com.example.personal_finance_manager.dto.auth.LoginRequest;
import com.example.personal_finance_manager.dto.auth.RegisterRequest;
import com.example.personal_finance_manager.service.AuthService;
import com.example.personal_finance_manager.service.UserService;
import com.example.personal_finance_manager.mapper.UserMapper;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.validation.Valid;
import java.nio.charset.StandardCharsets;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.context.SecurityContextRepository;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/auth")
@RequiredArgsConstructor
public class AuthController {

    private final AuthService authService;
    private final UserService userService;
    private final UserMapper userMapper;
    private final AuthenticationManager authenticationManager;
    private final SecurityContextRepository securityContextRepository;

    @GetMapping("/csrf")
    public CsrfToken csrf(CsrfToken token) {
        return token;
    }

    @PostMapping("/register")
    @ResponseStatus(HttpStatus.CREATED)
    public AuthResponse register(
            @Valid @RequestBody RegisterRequest body,
            HttpServletRequest request,
            HttpServletResponse response) {

        authService.register(body);

        return authenticate(
                body.email(),
                body.password(),
                request,
                response);
    }

    @PostMapping("/login")
    public AuthResponse login(
            @Valid @RequestBody LoginRequest body,
            HttpServletRequest request,
            HttpServletResponse response) {

        return authenticate(
                body.email(),
                body.password(),
                request,
                response);
    }

    @GetMapping("/me")
    public AuthResponse me(Authentication authentication) {
        var user = userMapper.toResponse(
                userService.getUser(
                        Long.valueOf(authentication.getName())));

        return new AuthResponse(
                user.id(),
                user.email(),
                user.currencyCode());
    }

    private AuthResponse authenticate(
            String email,
            String password,
            HttpServletRequest request,
            HttpServletResponse response) {

        if (password.getBytes(StandardCharsets.UTF_8).length > 72) {
            throw new ResponseStatusException(
                    HttpStatus.UNAUTHORIZED, "Invalid credentials");
        }

        Authentication authentication;

        try {
            authentication = authenticationManager.authenticate(
                    UsernamePasswordAuthenticationToken.unauthenticated(
                            email.strip(), password));
        } catch (AuthenticationException exception) {
            throw new ResponseStatusException(
                    HttpStatus.UNAUTHORIZED, "Invalid credentials");
        }

        if (request.getSession(false) != null) {
            request.getSession(false).invalidate();
        }

        SecurityContext context =
                SecurityContextHolder.createEmptyContext();

        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);

        securityContextRepository.saveContext(
                context, request, response);

        return me(authentication);
    }
}