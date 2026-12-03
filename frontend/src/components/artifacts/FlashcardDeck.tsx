import React, { useState } from "react";
import { ChevronLeft, ChevronRight, Lightbulb, RotateCw } from "lucide-react";
import type { FlashcardArtifact } from "../../types/workspace";

interface FlashcardDeckProps {
  artifact: FlashcardArtifact;
}

export const FlashcardDeck: React.FC<FlashcardDeckProps> = ({ artifact }) => {
  const [index, setIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const [showHint, setShowHint] = useState(false);

  const cards = artifact.cards;
  if (cards.length === 0) {
    return null;
  }

  const card = cards[index];

  const goTo = (nextIdx: number) => {
    const bounded = (nextIdx + cards.length) % cards.length;
    setIndex(bounded);
    setFlipped(false);
    setShowHint(false);
  };

  return (
    <section
      className="artifact-shell"
      aria-label={`Bộ Flashcards: ${artifact.title}`}
      onKeyDown={(e) => {
        if (e.key === "ArrowRight") goTo(index + 1);
        if (e.key === "ArrowLeft") goTo(index - 1);
      }}
    >
      <div className="artifact-header">
        <h3 className="artifact-title">{artifact.title}</h3>
        <span className="artifact-badge" data-testid="flashcard-counter">
          Thẻ {index + 1} / {cards.length}
        </span>
      </div>

      <div className="flashcard-stage">
        <button
          type="button"
          className="flashcard-button"
          aria-pressed={flipped}
          aria-label="Lật thẻ flashcard"
          onClick={() => setFlipped((prev) => !prev)}
        >
          <div className={`flashcard-inner ${flipped ? "flipped" : ""}`}>
            <div className="flashcard-face">
              <span className="flashcard-label">Mặt trước · Câu hỏi / Khái niệm</span>
              <div className="flashcard-body">{card.front}</div>
              <span className="flashcard-label" style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
                <RotateCw size={12} /> Bấm để lật xem đáp án
              </span>
            </div>

            <div className="flashcard-face flashcard-back">
              <span className="flashcard-label" style={{ color: "var(--signal-ok)" }}>
                Mặt sau · Giải đáp
              </span>
              <div className="flashcard-body">{card.back}</div>
              <span className="flashcard-label">
                {card.source_citation || "Nguồn tài liệu workspace"}
              </span>
            </div>
          </div>
        </button>
      </div>

      {card.hint && (
        <div>
          <button
            type="button"
            className="btn-ghost"
            style={{ padding: "4px 8px", fontSize: "0.78rem" }}
            onClick={() => setShowHint((prev) => !prev)}
          >
            <Lightbulb size={13} />
            <span>{showHint ? "Ẩn gợi ý" : "Xem gợi ý"}</span>
          </button>
          {showHint && (
            <p style={{ margin: "4px 0 0", fontSize: "0.84rem", color: "var(--ink-secondary)" }}>
              {card.hint}
            </p>
          )}
        </div>
      )}

      <div className="flashcard-controls">
        <button
          type="button"
          className="btn-secondary"
          onClick={() => goTo(index - 1)}
          aria-label="Thẻ trước"
        >
          <ChevronLeft size={15} />
          <span>Thẻ trước</span>
        </button>
        <button
          type="button"
          className="btn-secondary"
          onClick={() => setFlipped((prev) => !prev)}
        >
          <RotateCw size={14} />
          <span>Lật thẻ</span>
        </button>
        <button
          type="button"
          className="btn-secondary"
          onClick={() => goTo(index + 1)}
          aria-label="Thẻ tiếp theo"
        >
          <span>Thẻ sau</span>
          <ChevronRight size={15} />
        </button>
      </div>
    </section>
  );
};
