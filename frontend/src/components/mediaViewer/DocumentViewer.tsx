import NavigateBeforeIcon from "@mui/icons-material/NavigateBefore";
import NavigateNextIcon from "@mui/icons-material/NavigateNext";
import Box from "@mui/material/Box";
import CircularProgress from "@mui/material/CircularProgress";
import IconButton from "@mui/material/IconButton";
import Typography from "@mui/material/Typography";
import type { PDFDocumentProxy, PDFPageProxy } from "pdfjs-dist";
import { getDocument, GlobalWorkerOptions } from "pdfjs-dist";
import pdfWorkerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import { useEffect, useRef, useState } from "react";

import { useProtectedMediaState } from "@/hooks/useProtectedMedia";
import type { MediaRetrieve } from "@/types/collectionResponse";

GlobalWorkerOptions.workerSrc = pdfWorkerUrl;

type DocumentViewerProps = {
  media: MediaRetrieve;
};

type PdfPageProps = {
  page: PDFPageProxy;
  availableWidth: number;
};

function PdfPage({ page, availableWidth }: PdfPageProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [renderError, setRenderError] = useState(false);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || availableWidth <= 0) return;

    const baseViewport = page.getViewport({ scale: 1 });
    const displayScale = Math.min(availableWidth / baseViewport.width, 1.5);
    const pixelRatio = Math.min(window.devicePixelRatio || 1, 2);
    const viewport = page.getViewport({ scale: displayScale * pixelRatio });

    canvas.width = Math.ceil(viewport.width);
    canvas.height = Math.ceil(viewport.height);
    canvas.style.width = `${Math.ceil(viewport.width / pixelRatio)}px`;
    canvas.style.height = `${Math.ceil(viewport.height / pixelRatio)}px`;
    setRenderError(false);

    const renderTask = page.render({
      canvas,
      viewport,
    });
    let active = true;

    void renderTask.promise.catch(() => {
      if (active) setRenderError(true);
    });

    return () => {
      active = false;
      renderTask.cancel();
    };
  }, [availableWidth, page]);

  if (renderError) {
    return (
      <Typography role="alert" color="common.white">
        Unable to render this PDF page.
      </Typography>
    );
  }

  return (
    <Box
      component="canvas"
      ref={canvasRef}
      aria-label={`PDF page ${page.pageNumber}`}
      role="img"
      sx={{
        display: "block",
        maxWidth: "100%",
        height: "auto !important",
        bgcolor: "common.white",
        boxShadow: "0 16px 48px rgba(0, 0, 0, 0.45)",
      }}
    />
  );
}

function DocumentViewer({ media }: DocumentViewerProps) {
  const {
    url: documentUrl,
    isLoading: documentLoading,
    hasError: documentError,
  } = useProtectedMediaState(media.media_url);
  const containerRef = useRef<HTMLDivElement>(null);
  const [pdf, setPdf] = useState<PDFDocumentProxy | null>(null);
  const [loadedPage, setLoadedPage] = useState<{
    number: number;
    page: PDFPageProxy;
  } | null>(null);
  const [pageNumber, setPageNumber] = useState(1);
  const [availableWidth, setAvailableWidth] = useState(0);
  const [loadError, setLoadError] = useState(false);

  useEffect(() => {
    if (!documentUrl) return;

    let cancelled = false;
    const loadingTask = getDocument({
      url: documentUrl,
      useWasm: false,
    });

    void loadingTask.promise
      .then((document) => {
        if (cancelled) return;
        setPdf(document);
      })
      .catch(() => {
        if (!cancelled) setLoadError(true);
      });

    return () => {
      cancelled = true;
      void loadingTask.destroy();
    };
  }, [documentUrl]);

  useEffect(() => {
    if (!pdf) return;

    let cancelled = false;

    void pdf
      .getPage(pageNumber)
      .then((nextPage) => {
        if (!cancelled) setLoadedPage({ number: pageNumber, page: nextPage });
      })
      .catch(() => {
        if (!cancelled) setLoadError(true);
      });

    return () => {
      cancelled = true;
    };
  }, [pageNumber, pdf]);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const updateWidth = () => setAvailableWidth(container.clientWidth - 32);
    updateWidth();

    const resizeObserver = new ResizeObserver(updateWidth);
    resizeObserver.observe(container);

    return () => resizeObserver.disconnect();
  }, []);

  const page = loadedPage?.number === pageNumber ? loadedPage.page : null;
  const hasError = documentError || loadError;
  const isLoading = documentLoading || (!hasError && (!pdf || !page));

  return (
    <Box
      ref={containerRef}
      sx={{
        width: { xs: "100%", sm: "min(80%, 900px)" },
        height: "100%",
        minHeight: 0,
        overflow: "auto",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: hasError || isLoading ? "center" : "flex-start",
        px: 2,
        pb: 2,
        touchAction: "pan-x pan-y",
      }}
    >
      {hasError && (
        <Typography role="alert" color="common.white">
          Unable to load this document.
        </Typography>
      )}

      {!hasError && isLoading && <CircularProgress color="inherit" />}

      {!hasError && pdf && page && (
        <>
          <PdfPage page={page} availableWidth={availableWidth} />
          <Box
            sx={{
              position: "sticky",
              bottom: 0,
              mt: 1,
              display: "flex",
              alignItems: "center",
              gap: 1,
              px: 1,
              borderRadius: 2,
              bgcolor: "rgba(0, 0, 0, 0.72)",
              color: "common.white",
            }}
          >
            <IconButton
              aria-label="Previous PDF page"
              disabled={pageNumber === 1}
              onClick={() => setPageNumber((current) => current - 1)}
              color="inherit"
            >
              <NavigateBeforeIcon />
            </IconButton>
            <Typography variant="body2" aria-live="polite">
              {pageNumber} / {pdf.numPages}
            </Typography>
            <IconButton
              aria-label="Next PDF page"
              disabled={pageNumber === pdf.numPages}
              onClick={() => setPageNumber((current) => current + 1)}
              color="inherit"
            >
              <NavigateNextIcon />
            </IconButton>
          </Box>
        </>
      )}
    </Box>
  );
}

export default DocumentViewer;
