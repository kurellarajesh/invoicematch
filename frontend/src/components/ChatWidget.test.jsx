import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { ProtectedRoute } from "../auth/ProtectedRoute";
import { signIn } from "../test/helpers";
import { apiError, renderAt } from "../test/utils";
import Layout from "./Layout";

const HISTORY = [
  { id: 1, role: "user", content: "What is an exception?" },
  { id: 2, role: "assistant", content: "A discrepancy found while matching." },
];

function app(history = []) {
  signIn("VIEWER", { "/chat/history/": history });
  return renderAt(
    <Routes><Route element={<ProtectedRoute />}><Route element={<Layout />}><Route path="/" element={<p>home</p>} /></Route></Route></Routes>
  );
}
const openPanel = async () => userEvent.click(await screen.findByRole("button", { name: "Ask the assistant" }));

beforeEach(() => vi.restoreAllMocks());

describe("Chat assistant", () => {
  it("is closed by default and shows a greeting when there is no history", async () => {
    app();
    await screen.findByRole("button", { name: "Ask the assistant" });
    expect(screen.queryByRole("region", { name: "Assistant" })).not.toBeInTheDocument();
    await openPanel();
    expect(await screen.findByText(/Ask me how anything in InvoiceMatch works/)).toBeInTheDocument();
  });

  it("loads saved history when opened", async () => {
    app(HISTORY);
    await openPanel();
    expect(await screen.findByText("What is an exception?")).toBeInTheDocument();
    expect(screen.getByText("A discrepancy found while matching.")).toBeInTheDocument();
  });

  it("sends a question and shows the assistant's reply", async () => {
    app();
    const post = vi.spyOn(api, "post").mockResolvedValue({ data: { id: 9, role: "assistant", content: "Open the invoice and click Run matching." } });
    await openPanel();
    await userEvent.type(await screen.findByLabelText("Message"), "How do I match an invoice?");
    await userEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(await screen.findByText("Open the invoice and click Run matching.")).toBeInTheDocument();
    expect(screen.getByText("How do I match an invoice?")).toBeInTheDocument();
    expect(post).toHaveBeenCalledWith("/chat/", { message: "How do I match an invoice?" });
    expect(screen.getByLabelText("Message")).toHaveValue("");
  });

  it("keeps the question and explains when the assistant is unavailable", async () => {
    app();
    vi.spyOn(api, "post").mockRejectedValue(apiError(503, { code: "service_unavailable", message: "The assistant is not available right now.", details: {} }));
    await openPanel();
    await userEvent.type(await screen.findByLabelText("Message"), "Hello?");
    await userEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("not available right now");
    expect(screen.getByLabelText("Message")).toHaveValue("Hello?"); // the user can retry
    expect(screen.queryByText("Hello?", { selector: ".msg" })).not.toBeInTheDocument();
  });

  it("does not send blank messages", async () => {
    app();
    const post = vi.spyOn(api, "post");
    await openPanel();
    await screen.findByLabelText("Message");
    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
    await userEvent.type(screen.getByLabelText("Message"), "   ");
    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
    expect(post).not.toHaveBeenCalled();
  });

  it("clears the conversation after confirmation", async () => {
    app(HISTORY);
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const del = vi.spyOn(api, "delete").mockResolvedValue({});
    await openPanel();
    await userEvent.click(await screen.findByRole("button", { name: "Clear" }));
    await waitFor(() => expect(del).toHaveBeenCalledWith("/chat/history/"));
    expect(await screen.findByText(/Ask me how anything/)).toBeInTheDocument();
    expect(screen.queryByText("What is an exception?")).not.toBeInTheDocument();
  });

  it("can be closed again", async () => {
    app();
    await openPanel();
    await userEvent.click(await screen.findByRole("button", { name: "Close assistant" }));
    expect(screen.queryByRole("region", { name: "Assistant" })).not.toBeInTheDocument();
  });
});
