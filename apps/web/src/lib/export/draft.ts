import type { AnalysisResponse, StructuredOutput } from "@/lib/api/types";

export interface DraftSection {
  heading: string;
  paragraphs: string[];
}

export interface DraftDocument {
  title: string;
  sections: DraftSection[];
}

function bullets(items: string[]): string[] {
  return items.map((item) => `• ${item}`);
}

function citationLines(response: AnalysisResponse): string[] {
  return response.verified_citations.map((citation) => {
    const heading = `${citation.act_code} · Section ${citation.section_number} — ${citation.heading}`;
    return citation.quote_snippet
      ? `${heading} (cited: "${citation.quote_snippet}")`
      : heading;
  });
}

export function draftTitle(caseTitle: string): string {
  return `Draft for: ${caseTitle}`;
}

export function buildDraftDocument(
  response: AnalysisResponse,
  caseTitle: string,
): DraftDocument {
  const output: StructuredOutput | null = response.output;
  const sections: DraftSection[] = [];
  const disclaimer: DraftSection = {
    heading: "Important notice",
    paragraphs: [response.disclaimer],
  };

  if (!output) {
    return {
      title: draftTitle(caseTitle),
      sections: [disclaimer],
    };
  }

  sections.push({
    heading: "Role",
    paragraphs: [
      output.role_mode === "citizen"
        ? "Citizen guidance"
        : output.role_mode === "advocate"
          ? "Advocate case analysis"
          : "Investigating officer compliance review",
    ],
  });

  if (output.role_mode === "citizen") {
    sections.push({
      heading: "Plain-language summary",
      paragraphs: [output.plain_language_summary],
    });
    if (output.rights.length > 0) {
      sections.push({ heading: "Rights", paragraphs: bullets(output.rights) });
    }
    if (output.charge_breakdown.length > 0) {
      sections.push({
        heading: "Charge breakdown",
        paragraphs: output.charge_breakdown.map(
          (charge) =>
            `${charge.offence} — ${charge.section} · ${charge.nature} · ${charge.punishment}`,
        ),
      });
    }
    if (output.immediate_steps.length > 0) {
      sections.push({
        heading: "Immediate steps",
        paragraphs: bullets(output.immediate_steps),
      });
    }
  }

  if (output.role_mode === "advocate") {
    sections.push({
      heading: "Issue summary",
      paragraphs: [output.issue_summary],
    });
    if (output.applicable_law.length > 0) {
      sections.push({
        heading: "Applicable law",
        paragraphs: bullets(output.applicable_law),
      });
    }
    if (output.legal_ingredients.length > 0) {
      sections.push({
        heading: "Legal ingredients",
        paragraphs: bullets(output.legal_ingredients),
      });
    }
    if (output.supporting_arguments.length > 0) {
      sections.push({
        heading: "Supporting arguments",
        paragraphs: bullets(output.supporting_arguments),
      });
    }
    if (output.opposing_arguments.length > 0) {
      sections.push({
        heading: "Opposing arguments",
        paragraphs: bullets(output.opposing_arguments),
      });
    }
    if (output.procedural_lapses.length > 0) {
      sections.push({
        heading: "Procedural lapses",
        paragraphs: bullets(output.procedural_lapses),
      });
    }
  }

  if (output.role_mode === "police_io") {
    sections.push({
      heading: "Incident summary",
      paragraphs: [output.incident_summary],
    });
    if (output.recommended_sections.length > 0) {
      sections.push({
        heading: "Recommended sections",
        paragraphs: bullets(output.recommended_sections),
      });
    }
    if (output.compliance_checklist.length > 0) {
      sections.push({
        heading: "Compliance checklist",
        paragraphs: output.compliance_checklist.map(
          (item) =>
            `${item.requirement} — ${item.authority} · ${item.status} · ${item.note}`,
        ),
      });
    }
    if (output.charge_sheet_gaps.length > 0) {
      sections.push({
        heading: "Charge-sheet gaps",
        paragraphs: bullets(output.charge_sheet_gaps),
      });
    }
  }

  if (output.draft) {
    sections.push({
      heading: "Draft",
      paragraphs: output.draft.split(/\n{2,}/),
    });
  }

  const citations = citationLines(response);
  if (citations.length > 0) {
    sections.push({
      heading: "Verified citations",
      paragraphs: citations,
    });
  }

  sections.push(disclaimer);

  return { title: draftTitle(caseTitle), sections };
}

export function draftToPlainText(doc: DraftDocument): string {
  const parts = [doc.title, ""];
  for (const section of doc.sections) {
    parts.push(section.heading.toUpperCase(), "");
    for (const paragraph of section.paragraphs) {
      parts.push(paragraph, "");
    }
  }
  return parts.join("\n").trim();
}
