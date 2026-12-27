import { GlobalWorkerOptions, getDocument, type PDFDocumentProxy } from "pdfjs-dist";
import PdfWorker from "pdfjs-dist/build/pdf.worker.min.mjs?worker";
import { useEffect, useRef, useState } from "react";
import { requestFile } from "../api/client";
import { Alert, Loading } from "./ui";

const FIRST_PAGES = 10;
const ZOOM = [1, 1.5, 2, 3];

/**
 * PDF als Bild der Seiten (B-I-22, B-C-10). pdf.js zeichnet auf eine Leinwand: Skripte, Formulare und Verweise der
 * Datei bleiben wirkungslos, und der Browser braucht keinen eigenen PDF-Betrachter.
 */
export default function PdfView({ path, name }: { path: string; name: string }) {
  const [doc, setDoc] = useState<PDFDocumentProxy | null>(null);
  const [failed, setFailed] = useState(false);
  const [zoom, setZoom] = useState(0);
  const [shown, setShown] = useState(FIRST_PAGES);
  useEffect(() => {
    let gone = false;
    GlobalWorkerOptions.workerPort ??= new PdfWorker();
    const loading = requestFile("GET", path).then(async (blob) => {
      const data = new Uint8Array(await blob.arrayBuffer());
      return getDocument({ data, enableXfa: false }).promise;
    });
    loading.then(
      (d) => !gone && setDoc(d),
      () => !gone && setFailed(true),
    );
    return () => {
      gone = true;
      void loading.then((d) => d.loadingTask.destroy()).catch(() => {});
    };
  }, [path]);
  if (failed)
    return (
      <Alert kind="warn">
        Das PDF lässt sich hier nicht anzeigen. Bitte laden Sie das Original herunter.
      </Alert>
    );
  if (!doc) return <Loading />;
  const pages = Math.min(shown, doc.numPages);
  return (
    <div className="pdf">
      <div className="row pdf-tools">
        <span className="small muted">{doc.numPages === 1 ? "1 Seite" : `${doc.numPages} Seiten`}</span>
        <button
          type="button"
          className="btn small"
          aria-label="PDF verkleinern"
          disabled={zoom === 0}
          onClick={() => setZoom(zoom - 1)}
        >
          −
        </button>
        <button
          type="button"
          className="btn small"
          aria-label="PDF vergrößern"
          disabled={zoom === ZOOM.length - 1}
          onClick={() => setZoom(zoom + 1)}
        >
          +
        </button>
      </div>
      <div className="pdf-pages" role="region" aria-label={`Ansicht von ${name}`} tabIndex={0}>
        {Array.from({ length: pages }, (_, i) => (
          <PdfPage key={i} doc={doc} number={i + 1} zoom={ZOOM[zoom]!} />
        ))}
        {doc.numPages > pages && (
          <button type="button" className="btn" onClick={() => setShown(shown + FIRST_PAGES)}>
            Weitere Seiten anzeigen
          </button>
        )}
      </div>
    </div>
  );
}

function PdfPage({ doc, number, zoom }: { doc: PDFDocumentProxy; number: number; zoom: number }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    let cancel = () => {};
    let gone = false;
    void (async () => {
      const page = await doc.getPage(number);
      const target = canvas.current;
      if (gone || !target?.parentElement) return;
      const width = target.parentElement.clientWidth * zoom;
      const base = page.getViewport({ scale: 1 });
      // Höchstens 4000 Pixel Kantenlänge, sonst verweigern manche Browser die Leinwand
      const wanted = (width / base.width) * Math.min(window.devicePixelRatio || 1, 2);
      const viewport = page.getViewport({
        scale: Math.min(wanted, 4000 / Math.max(base.width, base.height)),
      });
      target.width = Math.floor(viewport.width);
      target.height = Math.floor(viewport.height);
      target.style.width = `${zoom * 100}%`;
      const task = page.render({ canvas: target, viewport });
      cancel = () => task.cancel();
      await task.promise;
    })().catch(() => {});
    return () => {
      gone = true;
      cancel();
    };
  }, [doc, number, zoom]);
  return <canvas ref={canvas} role="img" aria-label={`Seite ${number} von ${doc.numPages}`} />;
}
