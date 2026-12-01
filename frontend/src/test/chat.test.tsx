import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ConversationDetail, Message } from "../api/types";
import { citation, message, mockApi, renderApp, workspaceRoutes, type Route } from "./utils";

const conversation: ConversationDetail = {
  id: 4,
  title: "",
  message_count: 0,
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
  messages: [],
};

/** A tiny conversation store: messages added by the ask handler are returned by GET too. */
function chatRoutes(askHandler: Route["handler"]): Route[] {
  const messages: ConversationDetail["messages"] = [];
  return [
    ...workspaceRoutes(),
    { method: "POST", path: /\/conversations\/$/, handler: () => ({ status: 201, json: conversation }) },
    { method: "GET", path: /\/conversations\/4\/$/, handler: () => ({ json: { ...conversation, messages } }) },
    { method: "DELETE", path: /\/conversations\/4\/$/, handler: () => ({ status: 204 }) },
    {
      method: "POST",
      path: /\/conversations\/4\/messages\/$/,
      handler: async (body, url) => {
        const result = await askHandler(body, url);
        const json = result.json as { question?: Message; answer?: Message } | undefined;
        if (json?.question && json.answer) messages.push(json.question, json.answer);
        return result;
      },
    },
  ];
}

const question = (content: string) => message({ id: 1, role: "user", content });

async function ask(text: string) {
  const box = await screen.findByLabelText("Your question");
  await userEvent.type(box, `${text}{Enter}`);
}

describe("chat", () => {
  it("shows an answer with clickable citations that open the exact fragment", async () => {
    const calls = mockApi(
      chatRoutes((body) => ({
        status: 201,
        json: {
          question: question((body as { question: string }).question),
          answer: message({
            id: 2,
            content: "Water damage is **not covered** by the warranty [1]. Ignore [7].",
            citations: [citation],
          }),
        },
      })),
    );
    renderApp("/w/2", { token: "t" });

    await ask("Is water damage covered?");

    const cite = await screen.findByRole("button", { name: "Source 1: Handbook.pdf, page 3" });
    expect(screen.getByText("not covered").tagName).toBe("STRONG");
    // Citation numbers the server didn't return are never shown as links.
    expect(screen.queryByRole("button", { name: /Source 7/ })).not.toBeInTheDocument();
    expect(calls.find((c) => c.path.endsWith("/messages/"))?.body).toEqual({ question: "Is water damage covered?" });

    await userEvent.click(cite);
    const source = screen.getByRole("complementary", { name: "Source 1" });
    expect(within(source).getByText("Handbook.pdf")).toBeInTheDocument();
    expect(within(source).getByText("Page 3")).toBeInTheDocument();
    expect(within(source).getByText(citation.text)).toBeInTheDocument();

    await userEvent.click(within(source).getByRole("button", { name: "Close source" }));
    expect(screen.queryByRole("complementary", { name: "Source 1" })).not.toBeInTheDocument();
  });

  it("shows an honest 'not found' answer without sources", async () => {
    mockApi(
      chatRoutes(() => ({
        status: 201,
        json: {
          question: question("Who is the CEO?"),
          answer: message({
            id: 2,
            not_found: true,
            content: "I couldn't find enough information in this workspace's documents to answer that.",
          }),
        },
      })),
    );
    renderApp("/w/2", { token: "t" });

    await ask("Who is the CEO?");

    expect(await screen.findByText("Not found in your documents")).toBeInTheDocument();
    expect(screen.queryByText("Sources")).not.toBeInTheDocument();
  });

  it("explains when the AI is unavailable and keeps the question for a retry", async () => {
    const calls = mockApi(
      chatRoutes(() => ({ status: 503, json: { detail: "Gemini rate limit reached." } })),
    );
    renderApp("/w/2", { token: "t" });

    await ask("How fast are refunds?");

    expect(await screen.findByText("The AI assistant is temporarily unavailable")).toBeInTheDocument();
    expect(screen.getByLabelText("Your question")).toHaveValue("How fast are refunds?");
    // The empty conversation created for this question is cleaned up.
    expect(calls.some((c) => c.method === "DELETE" && c.path.endsWith("/conversations/4/"))).toBe(true);
  });

  it("saves feedback with a comment", async () => {
    const answer = message({ id: 9, content: "Refunds take 5 business days [1].", citations: [citation] });
    const calls = mockApi([
      ...workspaceRoutes(),
      {
        method: "GET",
        path: /\/conversations\/4\/$/,
        handler: () => ({ json: { ...conversation, title: "Refunds", messages: [question("How fast are refunds?"), answer] } }),
      },
      {
        method: "POST",
        path: /\/messages\/9\/feedback\/$/,
        handler: (body) => ({ json: { ...(body as object), updated_at: "2026-12-01T10:01:00Z" } }),
      },
    ]);
    renderApp("/w/2/c/4", { token: "t" });

    await userEvent.click(await screen.findByRole("button", { name: "Not helpful" }));
    expect(await screen.findByText("Thanks for the feedback")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Not helpful" })).toHaveAttribute("aria-pressed", "true");

    await userEvent.type(screen.getByLabelText("Comment"), "Missing the weekend rule");
    await userEvent.click(screen.getByRole("button", { name: "Send comment" }));

    expect(await screen.findByText("“Missing the weekend rule”")).toBeInTheDocument();
    const feedbackCalls = calls.filter((c) => c.path.endsWith("/feedback/"));
    expect(feedbackCalls.map((c) => c.body)).toEqual([
      { rating: "down", comment: "" },
      { rating: "down", comment: "Missing the weekend rule" },
    ]);
  });

  it("asks to upload a document first when nothing is ready", async () => {
    mockApi(workspaceRoutes({ documents: [] }));
    renderApp("/w/2", { token: "t" });

    expect(await screen.findByRole("heading", { name: "Add a document to get started" })).toBeInTheDocument();
    expect(screen.getByLabelText("Your question")).toBeDisabled();
  });
});
