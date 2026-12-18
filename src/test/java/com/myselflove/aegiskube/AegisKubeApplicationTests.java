package com.myselflove.aegiskube;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.resttestclient.TestRestTemplate;
import org.springframework.boot.resttestclient.autoconfigure.AutoConfigureTestRestTemplate;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.SpringBootTest.WebEnvironment;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

@SpringBootTest(webEnvironment = WebEnvironment.RANDOM_PORT)
@AutoConfigureTestRestTemplate
class AegisKubeApplicationTests {

	@Autowired
	private TestRestTemplate restTemplate;

	@Test
	void contextLoads() {
		assertNotNull(restTemplate);
	}

	@Test
	void homeResponseReturnsHealthyBanner() {
		String body = this.restTemplate.getForObject("/", String.class);
		assertEquals("AegisKube Platform — Healthy", body);
	}

	@Test
	@SuppressWarnings("unchecked")
	void statusEndpointReturnsServiceMetadata() {
		ResponseEntity<Map> response = this.restTemplate.getForEntity("/api/status", Map.class);
		assertEquals(HttpStatus.OK, response.getStatusCode());
		assertNotNull(response.getBody());
		assertEquals("UP", response.getBody().get("status"));
		assertEquals("aegiskube-app", response.getBody().get("service"));
	}

	@Test
	void actuatorHealthAndPrometheusEndpointsAreExposed() {
		ResponseEntity<String> health = this.restTemplate.getForEntity("/actuator/health", String.class);
		assertEquals(HttpStatus.OK, health.getStatusCode());
		assertTrue(health.getBody() != null && health.getBody().contains("UP"));

		// Trigger root endpoint once so custom Micrometer counter appears in Prometheus scrape output
		this.restTemplate.getForObject("/", String.class);
		ResponseEntity<String> metrics = this.restTemplate.getForEntity("/actuator/prometheus", String.class);
		assertEquals(HttpStatus.OK, metrics.getStatusCode());
		assertTrue(metrics.getBody() != null && metrics.getBody().contains("aegiskube_home_requests_total"));
	}
}
