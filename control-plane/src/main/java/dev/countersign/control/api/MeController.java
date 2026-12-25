package dev.countersign.control.api;

import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

/** Lets the console show the right buttons. The rule itself is enforced in SecuritySetup, not here. */
@RestController
class MeController {
  record Me(String name, boolean canDecide) {}

  @GetMapping("/api/me")
  Me me(Authentication person) {
    return new Me(person.getName(), person.getAuthorities().stream().anyMatch(a -> "ROLE_APPROVER".equals(a.getAuthority())));
  }
}
