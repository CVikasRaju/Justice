import { PDFDocument, StandardFonts, rgb } from "pdf-lib";

import type { DraftDocument } from "@/lib/export/draft";

const PAGE_WIDTH = 595;
const PAGE_HEIGHT = 842;
const MARGIN = 56;
const BODY_SIZE = 10.5;
const HEADING_SIZE = 13;
const LEADING = 15;

function wrap(text: string, maxChars: number): string[] {
  const lines: string[] = [];
  for (const rawLine of text.split("\n")) {
    let line = "";
    for (const word of rawLine.split(/\s+/).filter(Boolean)) {
      if (line.length === 0) {
        line = word;
      } else if (`${line} ${word}`.length <= maxChars) {
        line = `${line} ${word}`;
      } else {
        lines.push(line);
        line = word;
      }
    }
    lines.push(line);
  }
  return lines.length > 0 ? lines : [""];
}

export async function renderPdf(doc: DraftDocument): Promise<Uint8Array> {
  const pdf = await PDFDocument.create();
  const font = await pdf.embedFont(StandardFonts.Helvetica);
  const bold = await pdf.embedFont(StandardFonts.HelveticaBold);
  const maxChars = Math.floor((PAGE_WIDTH - 2 * MARGIN) / (BODY_SIZE * 0.5));

  let page = pdf.addPage([PAGE_WIDTH, PAGE_HEIGHT]);
  let cursor = PAGE_HEIGHT - MARGIN;

  function ensureSpace(needed: number): void {
    if (cursor - needed < MARGIN) {
      page = pdf.addPage([PAGE_WIDTH, PAGE_HEIGHT]);
      cursor = PAGE_HEIGHT - MARGIN;
    }
  }

  function write(text: string, size: number, useBold: boolean): void {
    for (const line of wrap(text, maxChars)) {
      ensureSpace(LEADING);
      page.drawText(line, {
        x: MARGIN,
        y: cursor,
        size,
        font: useBold ? bold : font,
        color: rgb(0.06, 0.1, 0.16),
      });
      cursor -= LEADING;
    }
  }

  write(doc.title, HEADING_SIZE, true);
  cursor -= 8;

  for (const section of doc.sections) {
    ensureSpace(LEADING * 2);
    write(section.heading, HEADING_SIZE, true);
    cursor -= 2;
    for (const paragraph of section.paragraphs) {
      write(paragraph, BODY_SIZE, false);
      cursor -= 4;
    }
    cursor -= 8;
  }

  return pdf.save();
}
