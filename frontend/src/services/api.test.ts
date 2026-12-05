import { ApiError, api, downloadReport } from "./api";
import { dateTime, ms, num, pct } from "./format";
import { mockFetch } from "../test-utils";

afterEach(() => vi.unstubAllGlobals());

describe("api client", () => {
  it("builds query strings and omits empty values", async () => {
    const fetchMock = mockFetch(() => ({ body: { items: [], total: 0, page: 1, page_size: 20 } }));
    await api.evaluations({ q: "abc", status: "", page: 2 });
    expect(fetchMock.mock.calls[0][0]).toBe("/api/evaluations?q=abc&page=2");
  });

  it("surfaces the server's detail message as ApiError", async () => {
    mockFetch(() => ({ status: 422, body: { detail: "conversation contains no non-empty turns" } }));
    await expect(api.evaluate({ transcript: "" })).rejects.toMatchObject({ status: 422, message: "conversation contains no non-empty turns" });
  });

  it("keeps field errors for validation responses", async () => {
    mockFetch(() => ({ status: 422, body: { detail: "Invalid request.", errors: [{ loc: ["body", "name"], msg: "Field required" }] } }));
    const error = (await api.createPolicy({} as never).catch((e: unknown) => e)) as ApiError;
    expect(error.fieldErrors[0].msg).toBe("Field required");
  });

  it("reports an unreachable backend clearly", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("network")));
    await expect(api.health()).rejects.toMatchObject({ status: 0, message: expect.stringContaining("Cannot reach") });
  });

  it("sends JSON bodies with the right method", async () => {
    const fetchMock = mockFetch(() => ({ body: {} }));
    await api.setPolicyEnabled("SEC-001", false);
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/policies/SEC-001/enabled");
    expect(init).toMatchObject({ method: "PATCH", body: JSON.stringify({ enabled: false }) });
  });

  it("download surfaces errors instead of saving them as a file", async () => {
    mockFetch(() => ({ status: 404, body: { detail: "no adversarial run has been recorded yet" } }));
    await expect(downloadReport("adversarial", "json")).rejects.toMatchObject({ message: "no adversarial run has been recorded yet" });
  });
});

describe("formatters", () => {
  it("handle null and numbers", () => {
    expect(pct(null)).toBe("—");
    expect(pct(0.9423)).toBe("94.2%");
    expect(num(1234567)).toBe(new Intl.NumberFormat().format(1234567));
    expect(ms(0.5)).toBe("0.50 ms");
    expect(ms(12.34)).toBe("12.3 ms");
    expect(dateTime("not a date")).toBe("not a date");
  });
});
