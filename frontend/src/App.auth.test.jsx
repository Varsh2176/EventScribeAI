import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";

vi.mock("./api/client", async () => {
  const actual = await vi.importActual("./api/client");
  return {
    ...actual,
    api: {
      ...actual.api,
      me: vi.fn(),
      register: vi.fn(),
      logout: vi.fn(),
      getSettings: vi.fn(),
    },
  };
});

describe("public and private routes", () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    window.history.pushState({}, "", "/");
  });

  it("sends an anonymous visitor from the dashboard to sign in", async () => {
    window.history.pushState({}, "", "/dashboard");
    render(<App />);
    expect(await screen.findByRole("heading", { name: "Welcome back" })).toBeInTheDocument();
    expect(document.querySelector(".sidebar")).toBeNull();
    expect(window.location.pathname).toBe("/signin");
    expect(window.location.search).toContain("next=%2Fdashboard");
  });

  it("keeps the landing page outside the application sidebar", async () => {
    render(<App />);
    expect(await screen.findByRole("heading", { name: "Beyond Documentation. Towards Intelligence." })).toBeInTheDocument();
    expect(document.querySelector(".sidebar")).toBeNull();
    expect(screen.getAllByRole("link", { name: "Sign In" }).length).toBeGreaterThan(0);
  });

  it("rejects a sign-up password that does not match", async () => {
    window.history.pushState({}, "", "/signup");
    render(<App />);
    await screen.findByRole("heading", { name: "Create your workspace" });
    await userEvent.type(screen.getByLabelText("Full name"), "Test Organizer");
    await userEvent.type(screen.getByLabelText("Email address"), "route.test@example.com");
    const passwords = screen.getAllByLabelText(/password/i);
    await userEvent.type(passwords[0], "Report1234");
    await userEvent.type(passwords[1], "Report1235");
    await userEvent.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Passwords do not match.");
  });
});
