from locust import HttpUser, task, between
import random


class SeckillUser(HttpUser):
    wait_time = between(0.5, 2)

    @task
    def seckill(self):
        user_id = random.randint(1, 1000)
        self.client.post(f"/api/voucher/seckill/1?user_id={user_id}")