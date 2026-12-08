"""Light local load check. Point it at an isolated API, not the live user database."""
from locust import HttpUser, between, task


class HealthUser(HttpUser):
    wait_time = between(0.3, 0.8)

    @task
    def health(self):
        self.client.get("/api/health")
