package dev.countersign.control.workflow;

import java.io.IOException;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.nio.file.Files;
import java.nio.file.Path;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;
import org.springframework.context.annotation.Profile;

/**
 * For crash tests only. Stops the whole process, with no clean-up, right before or after one named step.
 *
 * <p>The plan is a file holding, for example, "after mergeData". It is deleted first, so the next start runs normally.
 */
@Configuration
@Profile("chaos")
class ChaosActivities {
  @Bean
  @Primary
  ControlActivities crashing(ControlActivitiesImpl real, @Value("${CHAOS_PLAN}") Path plan) {
    return (ControlActivities) Proxy.newProxyInstance(getClass().getClassLoader(), new Class<?>[] {ControlActivities.class}, (p, method, args) -> {
      crashIf(plan, "before " + method.getName());
      try {
        Object result = method.invoke(real, args);
        crashIf(plan, "after " + method.getName());
        return result;
      } catch (InvocationTargetException e) {
        throw e.getCause();
      }
    });
  }

  private static void crashIf(Path plan, String point) throws IOException {
    if (Files.exists(plan) && Files.readString(plan).strip().equals(point)) {
      Files.delete(plan);
      Runtime.getRuntime().halt(137);
    }
  }
}
