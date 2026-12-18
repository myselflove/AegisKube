package com.myselflove.aegiskube;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Instant;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
@RestController
public class AegisKubeApplication {

	private final Counter homeRequestCounter;
	private final String appName;

	public AegisKubeApplication(
			MeterRegistry meterRegistry,
			@Value("${spring.application.name:aegiskube-app}") String appName) {
		this.appName = appName;
		this.homeRequestCounter = Counter.builder("aegiskube_home_requests_total")
				.description("Total HTTP requests served by the AegisKube root endpoint")
				.register(meterRegistry);
	}

	@GetMapping("/")
	public String home() {
		homeRequestCounter.increment();
		return "AegisKube Platform — Healthy";
	}

	@GetMapping("/api/status")
	public Map<String, Object> status() {
		return Map.of(
				"service", appName,
				"status", "UP",
				"javaVersion", System.getProperty("java.version"),
				"timestamp", Instant.now().toString()
		);
	}

	public static void main(String[] args) {
		SpringApplication.run(AegisKubeApplication.class, args);
	}
}
