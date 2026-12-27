/**
 * Turns Playwright's JSON report into a compact summary.json the orchestrator consumes:
 * totals, flaky tests (failed then passed on retry), and a categorised failure analysis.
 * Runs on Node >= 24 directly (native TypeScript type stripping), no build step.
 */
import { readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";

interface PwResult {
  status: string;
  duration: number;
  retry: number;
  error?: { message?: string };
  attachments?: { name: string; path?: string }[];
}
interface PwTest {
  status: "expected" | "unexpected" | "flaky" | "skipped";
  results: PwResult[];
}
interface PwSpec {
  title: string;
  file: string;
  tests: PwTest[];
}
interface PwSuite {
  title: string;
  specs?: PwSpec[];
  suites?: PwSuite[];
}
interface PwReport {
  stats: { duration: number; expected: number; unexpected: number; flaky: number; skipped: number };
  suites: PwSuite[];
}

export interface Failure {
  title: string;
  file: string;
  category: string;
  hint: string;
  error: string;
  screenshot?: string;
}

export interface UiSummary {
  total: number;
  passed: number;
  failed: number;
  skipped: number;
  flaky: number;
  duration_ms: number;
  pass_rate: number;
  flaky_tests: string[];
  failures: Failure[];
}

const CATEGORIES: { pattern: RegExp; category: string; hint: string }[] = [
  { pattern: /waiting for (locator|getByTestId)|element\(s\) not found|toBeVisible/i, category: "missing-element", hint: "A required element was not found or not visible. Check data-testid contracts and rendering." },
  { pattern: /timeout|timed out/i, category: "timeout", hint: "Something took too long. Check backend latency or a missing response." },
  { pattern: /net::|ECONNREFUSED|connection refused/i, category: "network", hint: "The app or API was unreachable. Check the server is running." },
  { pattern: /expect\(.*\)\.(toHaveText|toContain|toEqual|toBe|toHaveCount)/i, category: "assertion", hint: "The UI showed unexpected content. Compare expected vs. received in the report." },
];

const ANSI = /\u001b\[[0-9;]*m/g;

export function categorise(message: string): { category: string; hint: string } {
  const found = CATEGORIES.find((c) => c.pattern.test(message));
  return found ?? { category: "unknown", hint: "Open the trace for details." };
}

function* walk(suites: PwSuite[], parents: string[] = []): Generator<{ spec: PwSpec; path: string[] }> {
  for (const suite of suites) {
    const path = suite.title && !suite.title.endsWith(".ts") ? [...parents, suite.title] : parents;
    for (const spec of suite.specs ?? []) yield { spec, path };
    yield* walk(suite.suites ?? [], path);
  }
}

export function summarise(report: PwReport): UiSummary {
  const flakyTests: string[] = [];
  const failures: Failure[] = [];
  for (const { spec, path } of walk(report.suites)) {
    const title = [...path, spec.title].join(" › ");
    for (const t of spec.tests) {
      if (t.status === "flaky") flakyTests.push(title);
      if (t.status === "unexpected") {
        const last = t.results[t.results.length - 1];
        const error = (last?.error?.message ?? "").replace(ANSI, "").split("\n").slice(0, 4).join("\n");
        const screenshot = last?.attachments?.find((a) => a.name === "screenshot")?.path;
        failures.push({ title, file: spec.file, ...categorise(error), error, screenshot });
      }
    }
  }
  const { expected, unexpected, flaky, skipped, duration } = report.stats;
  const total = expected + unexpected + flaky + skipped;
  const passed = expected + flaky;
  return {
    total,
    passed,
    failed: unexpected,
    skipped,
    flaky,
    duration_ms: Math.round(duration),
    pass_rate: total - skipped > 0 ? Number((passed / (total - skipped)).toFixed(4)) : 0,
    flaky_tests: flakyTests,
    failures,
  };
}

function main(): void {
  const dir = resolve(process.argv[2] ?? "../../reports/ui");
  const report = JSON.parse(readFileSync(`${dir}/results.json`, "utf8")) as PwReport;
  const summary = summarise(report);
  writeFileSync(`${dir}/summary.json`, JSON.stringify(summary, null, 2));
  console.log(
    `UI Test Agent: ${summary.passed}/${summary.total} passed, ${summary.failed} failed, ` +
      `${summary.flaky} flaky, ${summary.skipped} skipped in ${(summary.duration_ms / 1000).toFixed(1)}s`,
  );
  for (const f of summary.failures) console.log(`  ✗ [${f.category}] ${f.title}\n    ${f.hint}`);
  for (const t of summary.flaky_tests) console.log(`  ⚠ flaky: ${t}`);
}

if (import.meta.url === `file://${process.argv[1]}`) main();
