import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { mockApi, page, renderApp, user, workspace, workspaceRoutes } from "./utils";

describe("workspaces", () => {
  it("invites a new user to create the first workspace and opens it", async () => {
    const created = { ...workspace, id: 8, name: "Customer support" };
    const calls = mockApi([
      { method: "GET", path: /\/api\/auth\/me\/$/, handler: () => ({ json: user }) },
      { method: "GET", path: /\/api\/workspaces\/$/, handler: () => ({ json: page([]) }) },
      { method: "POST", path: /\/api\/workspaces\/$/, handler: () => ({ status: 201, json: created }) },
      { method: "GET", path: /\/api\/workspaces\/8\/$/, handler: () => ({ json: created }) },
      { method: "GET", path: /\/api\/workspaces\/8\/documents\/$/, handler: () => ({ json: page([]) }) },
      { method: "GET", path: /\/api\/workspaces\/8\/conversations\/$/, handler: () => ({ json: page([]) }) },
    ]);
    renderApp("/", { token: "t" });

    await userEvent.click(await screen.findByRole("button", { name: "Create workspace" }));
    const dialog = screen.getByRole("dialog", { name: "New workspace" });

    // An empty name is caught before any request.
    await userEvent.click(within(dialog).getByRole("button", { name: "Create workspace" }));
    expect(within(dialog).getByText("Give the workspace a name.")).toBeInTheDocument();

    await userEvent.type(within(dialog).getByLabelText("Name"), "  Customer support ");
    await userEvent.click(within(dialog).getByRole("button", { name: "Create workspace" }));

    expect(await screen.findByRole("heading", { name: "Add a document to get started" })).toBeInTheDocument();
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({ name: "Customer support", description: "" });
    expect(screen.getByText('Workspace "Customer support" created')).toBeInTheDocument();
  });

  it("switches between workspaces from the header", async () => {
    const other = { ...workspace, id: 3, name: "People & Onboarding", role: "member" as const };
    mockApi([
      { method: "GET", path: /\/api\/workspaces\/$/, handler: () => ({ json: page([workspace, other]) }) },
      ...workspaceRoutes(),
      { method: "GET", path: /\/api\/workspaces\/3\/$/, handler: () => ({ json: other }) },
      { method: "GET", path: /\/api\/workspaces\/3\/documents\/$/, handler: () => ({ json: page([]) }) },
      { method: "GET", path: /\/api\/workspaces\/3\/conversations\/$/, handler: () => ({ json: page([]) }) },
    ]);
    renderApp("/w/2", { token: "t" });

    await userEvent.click(await screen.findByRole("button", { name: /Switch workspace/ }));
    await userEvent.click(await screen.findByRole("button", { name: "People & Onboarding" }));

    await waitFor(() =>
      expect(screen.getByRole("button", { name: /Workspace: People & Onboarding/ })).toBeInTheDocument(),
    );
  });

  it("shows a clear message for a workspace the user can't open", async () => {
    mockApi([
      { method: "GET", path: /\/api\/auth\/me\/$/, handler: () => ({ json: user }) },
      { method: "GET", path: /\/api\/workspaces\/99\/$/, handler: () => ({ status: 404, json: { detail: "Not found." } }) },
      { method: "GET", path: /\/api\/workspaces\/99\/documents\/$/, handler: () => ({ status: 404, json: {} }) },
      { method: "GET", path: /\/api\/workspaces\/99\/conversations\/$/, handler: () => ({ status: 404, json: {} }) },
    ]);
    renderApp("/w/99", { token: "t" });

    expect(await screen.findByText("Workspace not found")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "All workspaces" })).toHaveAttribute("href", "/");
  });
});

describe("conversations", () => {
  it("deletes a conversation after confirmation and returns to a new chat", async () => {
    const convo = { id: 4, title: "Refunds", message_count: 2, created_at: workspace.created_at, updated_at: workspace.updated_at };
    let deleted = false;
    const calls = mockApi([
      ...workspaceRoutes().filter((r) => !r.path.test("/api/workspaces/2/conversations/")),
      { method: "GET", path: /\/api\/workspaces\/2\/conversations\/$/, handler: () => ({ json: page(deleted ? [] : [convo]) }) },
      { method: "GET", path: /\/conversations\/4\/$/, handler: () => ({ json: { ...convo, messages: [] } }) },
      {
        method: "DELETE",
        path: /\/conversations\/4\/$/,
        handler: () => {
          deleted = true;
          return { status: 204 };
        },
      },
    ]);
    renderApp("/w/2/c/4", { token: "t" });

    await userEvent.click(await screen.findByRole("button", { name: "Delete conversation Refunds" }));
    await userEvent.click(screen.getByRole("button", { name: "Delete conversation" }));

    expect(await screen.findByText("Conversation deleted")).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "Ask your documents" })).toBeInTheDocument();
    expect(calls.some((c) => c.method === "DELETE")).toBe(true);
  });
});
