export type Citation = {
  source: string;
  section: string;
  quote: string;
  effective: string;
};
export type AdvisorResult = {
  status: string;
  planning?: "vertex";
  strategy_hash?: string;
  scenario?: string;
  summary?: string;
  summary_sources?: string[];
  kind?: "policy" | "insight";
  channel_revenue?: {
    rows: { channel: string; bookings: number; revenue: number }[];
    start: string;
    end: string;
    basis: string;
    source: string;
  };
  strategy?: {
    optimized: {
      strategy: { price: number; booking_limit: number };
      expected_net_revenue: number;
      displacement_probability: number;
    };
    baseline: { expected_net_revenue: number };
  };
  citations?: {
    policy?: Citation[];
    historical?: string;
    forecast?: string;
    market?: string;
  };
};
type Session = { csrf_token: string; hotel: string; can_approve: boolean; remaining_investigations?: number };
export async function request<T>(
  path: string,
  body: unknown,
  csrf?: string,
): Promise<T> {
  const response = await fetch("/api" + path, {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      ...(csrf ? { "X-CSRF-Token": csrf } : {}),
    },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new Error(
      typeof error?.detail === "string"
        ? error.detail
        : "The advisor request could not be completed.",
    );
  }
  return response.json() as Promise<T>;
}
export const redeem = (token: string) =>
  request<Session>("/sessions", { token });
export async function readEvents(
  id: string,
  signal: AbortSignal,
  onEvent: (event: string, value: Record<string, unknown>) => void,
) {
  const response = await fetch(
    "/api/investigations/" + encodeURIComponent(id) + "/events",
    { credentials: "same-origin", signal },
  );
  if (!response.ok || !response.body)
    throw new Error("Could not connect to the investigation.");
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let pending = "",
    complete = false;
  try {
    for (;;) {
      const chunk = await reader.read();
      if (chunk.done) break;
      pending += decoder.decode(chunk.value, { stream: true });
      let index = pending.indexOf("\n\n");
      while (index >= 0) {
        const message = pending.slice(0, index);
        pending = pending.slice(index + 2);
        const kind = message
          .split("\n")
          .find((x) => x.startsWith("event: "))
          ?.slice(7);
        const payload = message
          .split("\n")
          .filter((x) => x.startsWith("data: "))
          .map((x) => x.slice(6))
          .join("\n");
        if (kind && payload) {
          onEvent(kind, JSON.parse(payload));
          if (kind === "complete") complete = true;
        }
        index = pending.indexOf("\n\n");
      }
    }
    if (!complete)
      throw new Error("The investigation stream ended before completion.");
  } finally {
    reader.releaseLock();
  }
}
