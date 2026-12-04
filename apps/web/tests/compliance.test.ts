// @vitest-environment node

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

function read(relativePath: string): string {
  return readFileSync(
    fileURLToPath(new URL(`../src/${relativePath}`, import.meta.url)),
    "utf8",
  );
}

describe("BCI Rule 36 static compliance", () => {
  const directory = read("components/directory-browser.tsx");

  it("never renders ratings, reviews, testimonials, badges or paid placement", () => {
    expect(directory).not.toMatch(/Hire Now/);
    expect(directory).not.toMatch(/Call Now/);
    expect(directory).not.toMatch(/Top Lawyer/);
    expect(directory).not.toMatch(/★/);
    expect(directory).not.toMatch(/Featured/);
    expect(directory).not.toMatch(/Sponsored/);
    expect(directory).not.toMatch(/testimonial/i);
    expect(directory).not.toMatch(/<StarRating/);
    expect(directory).not.toMatch(/referral[- ]fee/i);
  });

  it("requires a self-initiated lookup acknowledgement", () => {
    expect(directory).toMatch(/self-initiated/i);
    expect(directory).toMatch(/Rule 36/);
    expect(directory).toMatch(/I am looking up an advocate of my own accord/);
    expect(directory).toMatch(/I am looking up an advocate/);
  });
});

describe("persistent disclaimer static compliance", () => {
  it("renders the legal disclaimer inside every AI result surface", () => {
    const result = read("components/analysis-result.tsx");
    expect(result).toMatch(
      /import \{ LegalDisclaimer \} from "@\/components\/legal-disclaimer"/,
    );
    expect(result).toMatch(/<LegalDisclaimer/);
  });

  it("routes every role workbench through the verified result component", () => {
    for (const component of [
      "components/analysis-workbench.tsx",
      "components/document-upload.tsx",
      "components/case-intake.tsx",
    ]) {
      expect(read(component)).toMatch(/AnalysisResult/);
    }
  });

  it("keeps the disclaimer text in one shared module", () => {
    const disclaimer = read("lib/legal/disclaimer.ts");
    expect(disclaimer).toMatch(/does not practise law/);
    expect(disclaimer).toMatch(/verify every/i);
    expect(disclaimer).toMatch(/against the official bare Act/);
  });
});
