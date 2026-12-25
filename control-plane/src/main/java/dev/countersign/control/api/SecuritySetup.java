package dev.countersign.control.api;

import dev.countersign.control.Settings;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

/** Two people for development: one may decide, one may look and report symptoms. The agent has no login at all. */
@Configuration
class SecuritySetup {
  @Bean
  PasswordEncoder passwords() {
    return PasswordEncoderFactories.createDelegatingPasswordEncoder();
  }

  @Bean
  UserDetailsService people(Settings settings, PasswordEncoder passwords) {
    return new InMemoryUserDetailsManager(
        User.withUsername("approver").password(passwords.encode(settings.approverPassword())).roles("APPROVER", "VIEWER").build(),
        User.withUsername("viewer").password(passwords.encode(settings.viewerPassword())).roles("VIEWER").build());
  }

  @Bean
  SecurityFilterChain rules(HttpSecurity http) throws Exception {
    return http
        .csrf(c -> c.disable()) // no cookies: every request carries its own credentials
        .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(r -> r
            .requestMatchers(HttpMethod.POST, "/api/incidents/*/decision").hasRole("APPROVER")
            .anyRequest().hasRole("VIEWER"))
        .httpBasic(Customizer.withDefaults())
        .build();
  }
}
