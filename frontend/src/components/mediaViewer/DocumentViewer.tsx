import NavigateBeforeIcon from "@mui/icons-material/NavigateBefore";
import NavigateNextIcon from "@mui/icons-material/NavigateNext";
import Box from "@mui/material/Box";
import CircularProgress from "@mui/material/CircularProgress";
import IconButton from "@mui/material/IconButton";
import Typography from "@mui/material/Typography";
import type { PDFDocumentProxy, PDFPageProxy } from "pdfjs-dist";
import { getDocument, GlobalWorkerOptions } from "pdfjs-dist";
import pdfWorkerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import { type TouchEvent, useEffect, useRef, useState } from "react";

import { useProtectedMediaState } from "@/hooks/useProtectedMedia";
import type { MediaRetrieve } from "@/types/collectionResponse";

GlobalWorkerOptions.workerSrc = pdfWorkerUrl;

type DocumentViewerProps = {
  media: MediaRetrieve;
};

type PdfPageProps = {
  page: PDFPageProxy;
  availableWidth: number;
  availableHeight: number;
  zoom: number;
};

function PdfPage({
  page,
  availableWidth,
  availableHeight,
  zoom,
}: PdfPageProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [renderError, setRenderError] = useState(false);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || availableWidth <= 0 || availableHeight <= 0) return;

    const baseViewport = page.getViewport({ scale: 1 });
    const displayScale =
      Math.min(
        availableWidth / baseViewport.width,
        availableHeight / baseViewport.height,
        1.5,
      ) * zoom;
    const pixelRatio = Math.min(window.devicePixelRatio || 1, 2);
    const viewport = page.getViewport({ scale: displayScale * pixelRatio });

    canvas.width = Math.ceil(viewport.width);
    canvas.height = Math.ceil(viewport.height);
    canvas.style.width = `${Math.ceil(viewport.width / pixelRatio)}px`;
    canvas.style.height = `${Math.ceil(viewport.height / pixelRatio)}px`;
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
  }, [availableHeight, availableWidth, page, zoom]);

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
  const scrollAreaRef = useRef<HTMLDivElement>(null);
  const pageElementsRef = useRef(new Map<number, HTMLDivElement>());
  const pinchRef = useRef<{ distance: number; zoom: number } | null>(null);
  const pinchWasActiveRef = useRef(false);
  const [pdf, setPdf] = useState<PDFDocumentProxy | null>(null);
  const [pages, setPages] = useState<PDFPageProxy[]>([]);
  const [pageNumber, setPageNumber] = useState(1);
  const [availableWidth, setAvailableWidth] = useState(0);
  const [availableHeight, setAvailableHeight] = useState(0);
  const [zoom, setZoom] = useState(1);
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

    void Promise.all(
      Array.from({ length: pdf.numPages }, (_, index) =>
        pdf.getPage(index + 1),
      ),
    )
      .then((loadedPages) => {
        if (!cancelled) setPages(loadedPages);
      })
      .catch(() => {
        if (!cancelled) setLoadError(true);
      });

    return () => {
      cancelled = true;
    };
  }, [pdf]);

  useEffect(() => {
    const scrollArea = scrollAreaRef.current;
    if (!scrollArea) return;

    const updateSize = () => {
      setAvailableWidth(scrollArea.clientWidth - 32);
      setAvailableHeight(scrollArea.clientHeight - 32);
    };
    updateSize();

    const resizeObserver = new ResizeObserver(updateSize);
    resizeObserver.observe(scrollArea);

    return () => resizeObserver.disconnect();
  }, []);

  function updateVisiblePage() {
    const scrollArea = scrollAreaRef.current;
    if (!scrollArea) return;

    const areaRect = scrollArea.getBoundingClientRect();
    const viewportCenter = areaRect.top + areaRect.height / 2;
    let closestPage = pageNumber;
    let closestDistance = Number.POSITIVE_INFINITY;

    for (const [number, element] of pageElementsRef.current) {
      const rect = element.getBoundingClientRect();
      const distance = Math.abs(rect.top + rect.height / 2 - viewportCenter);
      if (distance < closestDistance) {
        closestDistance = distance;
        closestPage = number;
      }
    }

    if (closestPage !== pageNumber) setPageNumber(closestPage);
  }

  function scrollToPage(number: number) {
    setPageNumber(number);
    pageElementsRef.current.get(number)?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
  }

  function getTouchDistance(event: TouchEvent) {
    const first = event.touches[0];
    const second = event.touches[1];
    return Math.hypot(
      second.clientX - first.clientX,
      second.clientY - first.clientY,
    );
  }

  function handleTouchStart(event: TouchEvent<HTMLDivElement>) {
    if (event.touches.length < 2) {
      pinchWasActiveRef.current = false;
      return;
    }

    event.preventDefault();
    event.stopPropagation();
    pinchWasActiveRef.current = true;
    pinchRef.current = {
      distance: getTouchDistance(event),
      zoom,
    };
  }

  function handleTouchMove(event: TouchEvent<HTMLDivElement>) {
    const pinch = pinchRef.current;
    if (!pinch || event.touches.length < 2) return;

    event.preventDefault();
    event.stopPropagation();
    const nextZoom = Math.min(
      4,
      Math.max(1, pinch.zoom * (getTouchDistance(event) / pinch.distance)),
    );
    setZoom(nextZoom);
  }

  function handleTouchEnd(event: TouchEvent<HTMLDivElement>) {
    if (!pinchWasActiveRef.current) return;

    event.stopPropagation();
    pinchRef.current = null;
  }

  const hasError = documentError || loadError;
  const isLoading =
    documentLoading || (!hasError && (!pdf || pages.length !== pdf.numPages));

  return (
    <Box
      sx={{
        width: { xs: "100%", sm: "min(80%, 900px)" },
        height: "100%",
        minHeight: 0,
        overflow: "hidden",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
      }}
    >
      <Box
        ref={scrollAreaRef}
        aria-label="PDF document"
        onScroll={updateVisiblePage}
        onTouchStart={handleTouchStart}
        onTouchMove={handleTouchMove}
        onTouchEnd={handleTouchEnd}
        onTouchCancel={handleTouchEnd}
        sx={{
          width: "100%",
          flex: 1,
          minHeight: 0,
          overflow: "auto",
          touchAction: "pan-x pan-y",
          overscrollBehavior: "contain",
        }}
      >
        <Box
          sx={{
            width: "100%",
            minHeight: "100%",
            py: 2,
            px: 2,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent:
              hasError || isLoading || pages.length === 1
                ? "center"
                : "flex-start",
            gap: 2,
          }}
        >
          {hasError && (
            <Typography role="alert" color="common.white">
              Unable to load this document.
            </Typography>
          )}

          {!hasError && isLoading && <CircularProgress color="inherit" />}

          {!hasError &&
            !isLoading &&
            pages.map((page) => (
              <Box
                key={page.pageNumber}
                ref={(element: HTMLDivElement | null) => {
                  if (element) {
                    pageElementsRef.current.set(page.pageNumber, element);
                  } else {
                    pageElementsRef.current.delete(page.pageNumber);
                  }
                }}
                sx={{
                  maxWidth: "100%",
                  scrollMarginTop: 16,
                  display: "flex",
                  justifyContent: "center",
                }}
              >
                <PdfPage
                  page={page}
                  availableWidth={availableWidth}
                  availableHeight={availableHeight}
                  zoom={zoom}
                />
              </Box>
            ))}
        </Box>
      </Box>

      {!hasError && !isLoading && pdf && (
        <Box
          sx={{
            flexShrink: 0,
            mb: 1,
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
            onClick={() => scrollToPage(pageNumber - 1)}
            color="inherit"
          >
            <NavigateBeforeIcon />
          </IconButton>
          <Typography variant="body2" aria-live="polite">
            {pageNumber} / {pdf.numPages} · {Math.round(zoom * 100)}%
          </Typography>
          <IconButton
            aria-label="Next PDF page"
            disabled={pageNumber === pdf.numPages}
            onClick={() => scrollToPage(pageNumber + 1)}
            color="inherit"
          >
            <NavigateNextIcon />
          </IconButton>
        </Box>
      )}
    </Box>
  );
}

export default DocumentViewer;
