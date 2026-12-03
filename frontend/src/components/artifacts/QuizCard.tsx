import React, { useState } from "react";
import { CheckCircle2, RotateCcw, XCircle } from "lucide-react";
import type { QuizArtifact } from "../../types/workspace";

interface QuizCardProps {
  artifact: QuizArtifact;
}

const OPTION_LETTERS = ["A", "B", "C", "D", "E", "F"];

export const QuizCard: React.FC<QuizCardProps> = ({ artifact }) => {
  const [selectedAnswers, setSelectedAnswers] = useState<Record<number, number>>({});

  const totalQuestions = artifact.questions.length;
  const answeredCount = Object.keys(selectedAnswers).length;
  const correctCount = artifact.questions.reduce((acc, q, idx) => {
    return selectedAnswers[idx] === q.correct_index ? acc + 1 : acc;
  }, 0);

  const handleSelect = (qIdx: number, optIdx: number) => {
    setSelectedAnswers((prev) => {
      if (prev[qIdx] !== undefined) return prev;
      return { ...prev, [qIdx]: optIdx };
    });
  };

  return (
    <section className="artifact-shell" aria-label={`Bài trắc nghiệm: ${artifact.title}`}>
      <div className="artifact-header">
        <div>
          <h3 className="artifact-title">{artifact.title}</h3>
          <span style={{ fontSize: "0.78rem", color: "var(--ink-secondary)" }}>
            Chọn đáp án để chấm điểm ngay tại chỗ
          </span>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <span className="artifact-badge" data-testid="quiz-score">
            Đúng {correctCount}/{totalQuestions} câu ({answeredCount}/{totalQuestions} đã trả lời)
          </span>
          {answeredCount > 0 && (
            <button
              type="button"
              className="btn-ghost"
              style={{ padding: "4px 8px", fontSize: "0.78rem" }}
              onClick={() => setSelectedAnswers({})}
            >
              <RotateCcw size={13} />
              <span>Làm lại</span>
            </button>
          )}
        </div>
      </div>

      {artifact.questions.map((q, qIdx) => {
        const chosen = selectedAnswers[qIdx];
        const isAnswered = chosen !== undefined;
        return (
          <div key={qIdx} className="quiz-question-block">
            <p className="quiz-q-text">
              Câu {qIdx + 1}. {q.question}
            </p>
            <div className="quiz-options">
              {q.options.map((opt, optIdx) => {
                let stateClass = "";
                if (isAnswered) {
                  if (optIdx === q.correct_index) {
                    stateClass = "correct";
                  } else if (optIdx === chosen) {
                    stateClass = "wrong";
                  }
                }
                return (
                  <button
                    key={optIdx}
                    type="button"
                    disabled={isAnswered}
                    className={`quiz-option-btn ${stateClass}`}
                    onClick={() => handleSelect(qIdx, optIdx)}
                  >
                    <strong style={{ fontFamily: "var(--font-mono)" }}>
                      {OPTION_LETTERS[optIdx] || optIdx + 1}.
                    </strong>
                    <span style={{ flex: 1 }}>{opt}</span>
                    {isAnswered && optIdx === q.correct_index && (
                      <CheckCircle2 size={16} color="var(--signal-ok)" />
                    )}
                    {isAnswered && optIdx === chosen && optIdx !== q.correct_index && (
                      <XCircle size={16} color="var(--signal-err)" />
                    )}
                  </button>
                );
              })}
            </div>

            {isAnswered && (
              <div className="quiz-explanation">
                <strong>Giải thích:</strong> {q.explanation}
                {q.source_citation && (
                  <span
                    style={{
                      marginLeft: 8,
                      fontFamily: "var(--font-mono)",
                      fontSize: "0.75rem",
                    }}
                  >
                    {q.source_citation}
                  </span>
                )}
              </div>
            )}
          </div>
        );
      })}
    </section>
  );
};
