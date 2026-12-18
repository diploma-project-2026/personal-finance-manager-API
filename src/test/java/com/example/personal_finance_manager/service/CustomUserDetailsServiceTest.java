package com.example.personal_finance_manager.service;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import com.example.personal_finance_manager.entity.User;
import com.example.personal_finance_manager.repository.UserRepository;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.security.core.userdetails.UsernameNotFoundException;

@ExtendWith(MockitoExtension.class)
class CustomUserDetailsServiceTest {

  @Mock private UserRepository userRepository;
  @InjectMocks private CustomUserDetailsService service;

  @Test
  void loadsUserByEmailAndUsesIdAsSecurityPrincipal() {
    User user = User.builder().id(7L).email("test@example.com").passwordHash("hash").build();
    when(userRepository.findByEmail("test@example.com")).thenReturn(Optional.of(user));

    var details = service.loadUserByUsername(" test@example.com ");

    assertEquals("7", details.getUsername());
    assertEquals("hash", details.getPassword());
    assertEquals(1, details.getAuthorities().size());
    assertTrue(
        details.getAuthorities().stream().anyMatch(a -> a.getAuthority().equals("ROLE_USER")));
  }

  @Test
  void rejectsUnknownEmail() {
    when(userRepository.findByEmail("missing@example.com")).thenReturn(Optional.empty());

    assertThrows(
        UsernameNotFoundException.class, () -> service.loadUserByUsername("missing@example.com"));
  }
}
