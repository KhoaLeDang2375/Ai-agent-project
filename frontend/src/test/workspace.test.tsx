import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { parseSseLines } from "../api/client";
import { FlashcardDeck } from "../components/artifacts/FlashcardDeck";
import { OutlineApprovalCard } from "../components/artifacts/OutlineApprovalCard";
import { QuizCard } from "../components/artifacts/QuizCard";
import type {
  FlashcardArtifact,
  QuizArtifact,
  ReportOutlineProposal,
} from "../types/workspace";

describe("Frontend Editorial Research Studio", () => {
  it("parses multi-chunk Vietnamese SSE frames preserving partial remainder", () => {
    const chunk1 =
      'event: session\ndata: {"session_id":"s-1"}\n\nevent: token\ndata: {"delta":"Xin ';
    const res1 = parseSseLines(chunk1);
    expect(res1.events).toHaveLength(1);
    expect(res1.events[0]).toEqual({
      event: "session",
      data: { session_id: "s-1" },
    });
    expect(res1.remainder).toBe('event: token\ndata: {"delta":"Xin ');

    const chunk2 = `${res1.remainder}chào tiếng Việt"}\n\n`;
    const res2 = parseSseLines(chunk2);
    expect(res2.events).toHaveLength(1);
    expect(res2.events[0]).toEqual({
      event: "token",
      data: { delta: "Xin chào tiếng Việt" },
    });
    expect(res2.remainder).toBe("");
  });

  it("grades QuizCard selections, updates score, and resets cleanly", () => {
    const quiz: QuizArtifact = {
      artifact_type: "quiz",
      title: "Kiểm tra Parent-Child RAG",
      questions: [
        {
          question: "Child chunk dùng để làm gì?",
          options: ["Tìm kiếm vector chính xác", "Xuất file Word"],
          correct_index: 0,
          explanation: "Child chunk nhỏ giúp truy xuất vector bám sát ý chi tiết.",
          source_citation: "[slide.pdf - Trang 3]",
        },
        {
          question: "LangGraph HITL dùng hàm nào?",
          options: ["sleep()", "interrupt()"],
          correct_index: 1,
          explanation: "interrupt() tạm dừng graph để chờ người dùng duyệt.",
        },
      ],
    };

    render(<QuizCard artifact={quiz} />);

    expect(screen.getByTestId("quiz-score")).toHaveTextContent("Đúng 0/2 câu");

    fireEvent.click(screen.getByText("Tìm kiếm vector chính xác"));
    expect(screen.getByTestId("quiz-score")).toHaveTextContent("Đúng 1/2 câu");
    expect(
      screen.getByText(/Child chunk nhỏ giúp truy xuất vector/)
    ).toBeInTheDocument();

    // Selecting wrong answer on question 2 does not increment score
    fireEvent.click(screen.getByText("sleep()"));
    expect(screen.getByTestId("quiz-score")).toHaveTextContent(
      "Đúng 1/2 câu (2/2 đã trả lời)"
    );

    // Reset
    fireEvent.click(screen.getByText("Làm lại"));
    expect(screen.getByTestId("quiz-score")).toHaveTextContent(
      "Đúng 0/2 câu (0/2 đã trả lời)"
    );
  });

  it("flips FlashcardDeck and navigates across cards", () => {
    const deck: FlashcardArtifact = {
      artifact_type: "flashcards",
      title: "Thẻ ghi nhớ RAG",
      cards: [
        {
          front: "E5 Embedding Prefix?",
          back: "Dùng 'query: ' cho truy vấn và 'passage: ' cho tài liệu.",
          hint: "Bắt đầu bằng chữ q và p",
          source_citation: "[notes.docx - Trang 1]",
        },
        {
          front: "STT Dual-mode?",
          back: "faster-whisper local hoặc Groq Whisper API.",
        },
      ],
    };

    render(<FlashcardDeck artifact={deck} />);

    expect(screen.getByTestId("flashcard-counter")).toHaveTextContent("Thẻ 1 / 2");
    const cardBtn = screen.getByRole("button", { name: "Lật thẻ flashcard" });
    expect(cardBtn).toHaveAttribute("aria-pressed", "false");

    fireEvent.click(cardBtn);
    expect(cardBtn).toHaveAttribute("aria-pressed", "true");

    fireEvent.click(screen.getByText("Xem gợi ý"));
    expect(screen.getByText("Bắt đầu bằng chữ q và p")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Thẻ tiếp theo" }));
    expect(screen.getByTestId("flashcard-counter")).toHaveTextContent("Thẻ 2 / 2");
    expect(screen.getByText("STT Dual-mode?")).toBeInTheDocument();
  });

  it("allows editing OutlineApprovalCard and submits approval decision", async () => {
    const proposal: ReportOutlineProposal = {
      title: "Báo cáo RAG Ban đầu",
      export_format: "docx",
      sections: [
        {
          heading: "1. Giới thiệu",
          key_points: ["Mục tiêu", "Phạm vi"],
        },
      ],
    };
    const onSubmit = vi.fn().mockResolvedValue(undefined);

    render(
      <OutlineApprovalCard
        initialOutline={proposal}
        promptMessage="Kiểm tra dàn ý trước khi xuất file."
        onSubmitDecision={onSubmit}
      />
    );

    const titleInput = screen.getByLabelText("Tiêu đề báo cáo");
    fireEvent.change(titleInput, { target: { value: "Báo cáo RAG Hoàn chỉnh" } });

    const formatSelect = screen.getByLabelText("Định dạng xuất");
    fireEvent.change(formatSelect, { target: { value: "md" } });

    const headingInput = screen.getByLabelText("Tiêu đề mục 1");
    fireEvent.change(headingInput, { target: { value: "1. Tổng quan Kiến trúc" } });

    const feedbackInput = screen.getByLabelText(/Ghi chú bổ sung/);
    fireEvent.change(feedbackInput, { target: { value: "Thêm trích dẫn trang PDF" } });

    fireEvent.click(screen.getByRole("button", { name: /Duyệt & Xuất/ }));

    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1));
    expect(onSubmit).toHaveBeenCalledWith({
      approved: true,
      outline: {
        title: "Báo cáo RAG Hoàn chỉnh",
        export_format: "md",
        sections: [
          {
            heading: "1. Tổng quan Kiến trúc",
            key_points: ["Mục tiêu", "Phạm vi"],
          },
        ],
      },
      feedback: "Thêm trích dẫn trang PDF",
    });
  });
});
