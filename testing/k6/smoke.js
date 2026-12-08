import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  vus: 5,
  duration: "20s",
  thresholds: {
    http_req_failed: ["rate<0.05"],
    http_req_duration: ["p(95)<3000"],
  },
};

const base = __ENV.BASE_URL || "http://127.0.0.1:8010";

export default function () {
  const health = http.get(`${base}/api/health`);
  check(health, { "health is 200": (res) => res.status === 200 });

  const login = http.post(
    `${base}/api/auth/login`,
    JSON.stringify({
      email: "organizer@eventscribe.local",
      password: "demo1234",
      remember: false,
    }),
    { headers: { "Content-Type": "application/json" } },
  );
  check(login, { "login is 200": (res) => res.status === 200 });
  sleep(0.4);
}
