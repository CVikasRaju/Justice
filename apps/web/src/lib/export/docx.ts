import {
  Document,
  HeadingLevel,
  Packer,
  Paragraph,
  TextRun,
} from "docx";

import type { DraftDocument } from "@/lib/export/draft";

export async function renderDocx(doc: DraftDocument): Promise<Uint8Array> {
  const children: Paragraph[] = [
    new Paragraph({ text: doc.title, heading: HeadingLevel.HEADING_1 }),
  ];

  for (const section of doc.sections) {
    children.push(
      new Paragraph({ text: section.heading, heading: HeadingLevel.HEADING_2 }),
    );
    for (const paragraph of section.paragraphs) {
      children.push(
        new Paragraph({
          children: [new TextRun({ text: paragraph, size: 21 })],
          spacing: { after: 120 },
        }),
      );
    }
  }

  const document = new Document({
    creator: "NyayaSetu AI",
    title: doc.title,
    sections: [
      {
        properties: {},
        children,
      },
    ],
  });

  const buffer = await Packer.toBuffer(document);
  return new Uint8Array(buffer);
}
