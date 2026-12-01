import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { mockApi, page, renderApp, user, workspace } from "./utils";

describe("login", () => {
  it("validates the form before calling the API", async () => {
    const calls = mockApi([]);
    renderApp("/login");

    await userEvent.click(screen.getByRole("button", { name: "Log in" }));
    expect(screen.getByText("Enter your email.")).toBeInTheDocument();
    expect(screen.getByText("Enter your password.")).toBeInTheDocument();

    await userEvent.type(screen.getByLabelText("Email"), "not-an-email");
    await userEvent.click(screen.getByRole("button", { name: "Log in" }));
    expect(screen.getByText("Enter a valid email address.")).toBeInTheDocument();
    expect(calls).toHaveLength(0);
  });

  it("logs in, stores the token and opens the workspaces", async () => {
    const calls = mockApi([
      { method: "POST", path: /\/api\/auth\/login\/$/, handler: () => ({ json: { token: "abc123", user } }) },
      { method: "GET", path: /\/api\/workspaces\/$/, handler: () => ({ json: page([workspace]) }) },
    ]);
    renderApp("/login");

    await userEvent.type(screen.getByLabelText("Email"), "Demo@Example.com ");
    await userEvent.type(screen.getByLabelText("Password"), "Str0ng-pass-123");
    await userEvent.click(screen.getByRole("button", { name: "Log in" }));

    expect(await screen.findByRole("heading", { name: "Welcome back, Demo" })).toBeInTheDocument();
    expect(await screen.findByRole("link", { name: /Acme Support/ })).toHaveAttribute("href", "/w/2");
    expect(localStorage.getItem("kb.token")).toBe("abc123");
    expect(calls[0].body).toEqual({ email: "Demo@Example.com", password: "Str0ng-pass-123" });
    // Later requests carry the token.
    expect(calls[1].headers.get("Authorization")).toBe("Token abc123");
  });

  it("shows the server's message for wrong credentials", async () => {
    mockApi([
      {
        method: "POST",
        path: /\/api\/auth\/login\/$/,
        handler: () => ({ status: 400, json: { non_field_errors: ["Invalid email or password."] } }),
      },
    ]);
    renderApp("/login");

    await userEvent.type(screen.getByLabelText("Email"), "demo@example.com");
    await userEvent.type(screen.getByLabelText("Password"), "wrong-password");
    await userEvent.click(screen.getByRole("button", { name: "Log in" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid email or password.");
  });

  it("shows field errors from registration", async () => {
    mockApi([
      {
        method: "POST",
        path: /\/api\/auth\/register\/$/,
        handler: () => ({ status: 400, json: { email: ["A user with this email already exists."] } }),
      },
    ]);
    renderApp("/register");

    await userEvent.type(screen.getByLabelText("Email"), "demo@example.com");
    await userEvent.type(screen.getByLabelText("Password"), "Str0ng-pass-123");
    await userEvent.click(screen.getByRole("button", { name: "Create account" }));

    expect(await screen.findByText("A user with this email already exists.")).toBeInTheDocument();
    expect(screen.getByLabelText("Email")).toHaveAttribute("aria-invalid", "true");
  });

  it("sends anonymous visitors to the login page", async () => {
    mockApi([]);
    renderApp("/w/2");
    expect(await screen.findByRole("heading", { name: "Log in to your knowledge base" })).toBeInTheDocument();
  });

  it("drops an expired token and asks to log in again", async () => {
    mockApi([{ method: "GET", path: /\/api\/auth\/me\/$/, handler: () => ({ status: 401, json: { detail: "Invalid token." } }) }]);
    renderApp("/", { token: "expired" });
    expect(await screen.findByRole("heading", { name: "Log in to your knowledge base" })).toBeInTheDocument();
    expect(localStorage.getItem("kb.token")).toBeNull();
  });
});
