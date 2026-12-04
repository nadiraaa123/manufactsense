import { AxiosError, AxiosHeaders } from "axios";
import { describe, expect, it } from "vitest";

import { errorMessage } from "@/lib/api";

function axiosError(status?: number, data?: unknown) {
  const config = { headers: new AxiosHeaders() };
  const response = status ? { status, statusText: "", data, headers: {}, config } : undefined;
  return new AxiosError("failed", "ERR", config, undefined, response);
}

describe("errorMessage", () => {
  it("explains unreachable API", () => {
    expect(errorMessage(axiosError())).toMatch(/Cannot reach the ManuSense API/);
  });
  it("uses the API detail message", () => {
    expect(errorMessage(axiosError(409, { detail: "Only staged imports can be discarded" }))).toBe("Only staged imports can be discarded");
  });
  it("joins field validation errors", () => {
    expect(errorMessage(axiosError(422, { errors: [{ field: "torque_nm", message: "must be ≤ 150" }, { field: "", message: "bad body" }] })))
      .toBe("torque_nm: must be ≤ 150; bad body");
  });
  it("falls back to the status code", () => {
    expect(errorMessage(axiosError(500, "<html>"))).toBe("Request failed (500).");
  });
  it("handles plain errors", () => {
    expect(errorMessage(new Error("boom"))).toBe("boom");
    expect(errorMessage("x")).toBe("Unexpected error.");
  });
});
