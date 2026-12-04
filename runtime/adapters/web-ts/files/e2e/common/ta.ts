/**
 * test-architect shared helpers (runner: @playwright/test). Config comes from env vars only;
 * sample values are never used as defaults.
 *
 * Env vars
 * - TA_API_BASE_URL (required): base URL of the target API, e.g. the server started inside the dock
 * - TA_API_TOKEN (optional): Authorization: Bearer token. Never write its value to docs or logs
 * - TA_API_HEADERS (optional): extra headers as a JSON object
 * - TA_API_TIMEOUT (optional): request timeout in seconds, default 10
 * - TA_GRAPHQL_PATH (required when using GraphQL): GraphQL path relative to the base URL
 * - TA_WEB_BASE_URL (required for the e2e project): base URL of the web UI started inside the dock
 */
import { randomBytes } from "node:crypto";
import { request, type APIRequestContext, type APIResponse } from "@playwright/test";

export class ConfigError extends Error {}

export function requireEnv(name: string): string {
  const value = (process.env[name] ?? "").trim();
  if (!value) {
    throw new ConfigError(
      `Environment variable ${name} is required (no default). See the run command in tests-temp/.ta/rules/api.md`,
    );
  }
  return value;
}

export function apiHeaders(): Record<string, string> {
  const headers: Record<string, string> = {};
  const extra = (process.env.TA_API_HEADERS ?? "").trim();
  if (extra) {
    let parsed: unknown;
    try {
      parsed = JSON.parse(extra);
    } catch (err) {
      throw new ConfigError(`TA_API_HEADERS must be a JSON object: ${(err as Error).message}`);
    }
    if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
      throw new ConfigError("TA_API_HEADERS must be a JSON object");
    }
    for (const [k, v] of Object.entries(parsed)) headers[k] = String(v);
  }
  const token = (process.env.TA_API_TOKEN ?? "").trim();
  if (token) headers.Authorization = `Bearer ${token}`;
  return headers;
}

export async function newApiContext(): Promise<APIRequestContext> {
  const base = requireEnv("TA_API_BASE_URL");
  const timeout = Number(process.env.TA_API_TIMEOUT ?? "10");
  if (!Number.isFinite(timeout) || timeout <= 0) throw new ConfigError("TA_API_TIMEOUT must be a positive number");
  // Trailing slash so relative paths ("items") resolve under a base that has a path prefix.
  return request.newContext({
    baseURL: base.endsWith("/") ? base : `${base}/`,
    extraHTTPHeaders: apiHeaders(),
    timeout: timeout * 1000,
  });
}

/** Paths in tests are written as "/items"; strip the leading slash so they stay under the base path. */
export function rel(path: string): string {
  return path.replace(/^\/+/, "");
}

export function graphqlPath(): string {
  const path = requireEnv("TA_GRAPHQL_PATH");
  if (!(path.startsWith("/") || path.includes("://")) || /^[A-Za-z]:/.test(path)) {
    throw new ConfigError(
      `TA_GRAPHQL_PATH is not a URL path: ${JSON.stringify(path)}. Windows Git Bash may convert values ` +
        "starting with / into file paths; set MSYS_NO_PATHCONV=1 as well",
    );
  }
  return path;
}

export class GraphQLResponseError extends Error {}

type GqlBody = { query: string; variables?: Record<string, unknown>; operationName?: string };

/** data() accepts only error-free responses; errors() accepts only responses that carry errors. */
export class GraphQL {
  constructor(
    private readonly api: APIRequestContext,
    private readonly path: string,
  ) {}

  execute(query: string, variables?: Record<string, unknown>, operationName?: string): Promise<APIResponse> {
    const body: GqlBody = { query };
    if (variables !== undefined) body.variables = variables;
    if (operationName) body.operationName = operationName;
    const target = this.path.includes("://") ? this.path : rel(this.path);
    return this.api.post(target, { data: body });
  }

  async data(query: string, variables?: Record<string, unknown>, operationName?: string): Promise<Record<string, any>> {
    const resp = await this.execute(query, variables, operationName);
    const payload = await jsonObject(resp);
    if (resp.status() !== 200 || payload.errors) {
      throw new GraphQLResponseError(`GraphQL error response ${resp.status()}: ${JSON.stringify(payload.errors)}`);
    }
    if (typeof payload.data !== "object" || payload.data === null || Array.isArray(payload.data)) {
      throw new GraphQLResponseError(`GraphQL data is not an object: ${JSON.stringify(payload.data)}`);
    }
    return payload.data as Record<string, any>;
  }

  async errors(query: string, variables?: Record<string, unknown>, operationName?: string): Promise<any[]> {
    const resp = await this.execute(query, variables, operationName);
    const errors = (await jsonObject(resp)).errors;
    if (!Array.isArray(errors) || errors.length === 0) {
      throw new GraphQLResponseError(`Expected errors but got a success response ${resp.status()}`);
    }
    return errors;
  }
}

async function jsonObject(resp: APIResponse): Promise<Record<string, any>> {
  let payload: unknown;
  try {
    payload = await resp.json();
  } catch {
    throw new GraphQLResponseError(`Non-JSON response ${resp.status()}: ${(await resp.text()).slice(0, 200)}`);
  }
  if (typeof payload !== "object" || payload === null || Array.isArray(payload)) {
    throw new GraphQLResponseError(`Response top level is not an object: ${JSON.stringify(payload)}`);
  }
  return payload as Record<string, any>;
}

const stamp = new Date().toISOString().replace(/[-:T]/g, "").slice(0, 14);
export const RUN_ID = `${stamp}-${randomBytes(3).toString("hex")}`;
export const NAME_PREFIX = "ta";
let counter = 0;

/** A name used only by this run (per worker). Cleanup deletes only what carries this prefix. */
export function unique(label = "item"): string {
  counter += 1;
  return `${NAME_PREFIX}-${RUN_ID}-${label}-${counter}`;
}

export function isMine(name: unknown): boolean {
  return typeof name === "string" && name.startsWith(`${NAME_PREFIX}-${RUN_ID}-`);
}

/** Register undo actions for created resources; run them in reverse at test end. Failures are not hidden. */
export class Cleanup {
  private actions: Array<[string, () => unknown | Promise<unknown>]> = [];

  add(label: string, action: () => unknown | Promise<unknown>): void {
    this.actions.push([label, action]);
  }

  async run(): Promise<void> {
    const failures: string[] = [];
    while (this.actions.length) {
      const [label, action] = this.actions.pop()!;
      try {
        await action();
      } catch (err) {
        failures.push(`${label}: ${(err as Error).message}`);
      }
    }
    if (failures.length) throw new Error(`Cleanup failed (data may remain): ${failures.join("; ")}`);
  }
}
