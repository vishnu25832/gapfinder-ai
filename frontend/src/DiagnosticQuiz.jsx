import { useEffect, useState } from "react";
import {
  AlertCircle,
  Award,
  BookOpen,
  CheckCircle2,
  CircleHelp,
  LoaderCircle,
  RotateCcw,
  Send,
  XCircle,
} from "lucide-react";

import { getTopics, generateQuiz, submitQuiz } from "./api";

function DiagnosticQuiz() {
  const [topics, setTopics] = useState([]);
  const [topicId, setTopicId] = useState("");
  const [difficulty, setDifficulty] = useState("medium");
  const [count, setCount] = useState(10);

  const [questions, setQuestions] = useState([]);
  const [sessionId, setSessionId] = useState(null);
  const [answers, setAnswers] = useState({});
  const [result, setResult] = useState(null);

  const [loadingTopics, setLoadingTopics] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    loadTopics();
  }, []);

  const loadTopics = async () => {
    setLoadingTopics(true);
    setError("");

    try {
      const data = await getTopics();
      const topicList = Array.isArray(data) ? data : data.topics || [];

      setTopics(topicList);

      if (topicList.length > 0) {
        setTopicId(String(topicList[0].id));
      }
    } catch (err) {
      setError(
        err.response?.data?.detail || "Unable to load your topics."
      );
    } finally {
      setLoadingTopics(false);
    }
  };

  const handleGenerate = async (event) => {
    event.preventDefault();

    if (!topicId) {
      setError("Please select a topic.");
      return;
    }

    setGenerating(true);
    setError("");

    try {
      const data = await generateQuiz({
        topic_id: Number(topicId),
        count: Number(count),
        difficulty,
      });

      if (!data.questions?.length) {
        throw new Error("The backend returned no questions.");
      }

      setQuestions(data.questions);
      setSessionId(data.session_id);
      setAnswers({});
      setResult(null);
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          err.message ||
          "Unable to generate the quiz."
      );
    } finally {
      setGenerating(false);
    }
  };

  const handleAnswer = (questionId, option) => {
    setAnswers((previous) => ({
      ...previous,
      [questionId]: option,
    }));
  };

  const handleSubmit = async () => {
    if (Object.keys(answers).length !== questions.length) {
      setError("Please answer every question before submitting.");
      return;
    }

    setSubmitting(true);
    setError("");

    const payload = {
      session_id: sessionId,
      answers: questions.map((question) => ({
        question_id: question.question_id,
        selected_answer: answers[question.question_id],
      })),
    };

    try {
      const data = await submitQuiz(payload);
      setResult(data);
    } catch (err) {
      setError(
        err.response?.data?.detail || "Unable to submit your quiz."
      );
    } finally {
      setSubmitting(false);
    }
  };

  const resetQuiz = () => {
    setQuestions([]);
    setSessionId(null);
    setAnswers({});
    setResult(null);
    setError("");
  };

  const selectedTopic = topics.find(
    (topic) => String(topic.id) === String(topicId)
  );

  if (loadingTopics) {
    return (
      <div className="quiz-loading">
        <LoaderCircle className="spin" size={30} />
        <p>Loading your syllabus topics...</p>
      </div>
    );
  }

  if (result) {
    return (
      <div className="quiz-page">
        <div className="quiz-heading">
          <div>
            <span className="eyebrow">QUIZ COMPLETED</span>
            <h2>Your Diagnostic Results</h2>
            <p>Review your answers and understand your performance.</p>
          </div>
        </div>

        <div className="quiz-result-card">
          <div className="quiz-result-icon">
            <Award size={34} />
          </div>

          <div className="quiz-result-score">
            {result.accuracy}%
          </div>

          <h3>
            {result.accuracy >= 80
              ? "Excellent performance!"
              : result.accuracy >= 50
              ? "Good effort. Keep improving."
              : "More practice is needed."}
          </h3>

          <p>{selectedTopic?.name || "Diagnostic Quiz"}</p>

          <div className="quiz-result-stats">
            <div>
              <strong>{result.total_questions}</strong>
              <span>Total Questions</span>
            </div>
            <div>
              <strong>{result.correct_answers}</strong>
              <span>Correct Answers</span>
            </div>
            <div>
              <strong>{result.incorrect_answers}</strong>
              <span>Incorrect Answers</span>
            </div>
          </div>
        </div>

        <div className="quiz-review-heading">
          <div>
            <h3>Answer Review</h3>
            <p>Correct answers and explanations for each question.</p>
          </div>
          <button className="quiz-secondary-button" onClick={resetQuiz}>
            <RotateCcw size={16} /> New Quiz
          </button>
        </div>

        <div className="quiz-question-list">
          {result.review?.map((item, index) => (
            <div
              className={`quiz-review-card ${
                item.is_correct ? "correct" : "incorrect"
              }`}
              key={item.question_id}
            >
              <div className="quiz-review-status">
                {item.is_correct ? (
                  <CheckCircle2 size={19} />
                ) : (
                  <XCircle size={19} />
                )}
                <span>
                  Question {index + 1} ·{" "}
                  {item.is_correct ? "Correct" : "Incorrect"}
                </span>
              </div>

              <h4>{item.question}</h4>

              <p>
                Your answer:{" "}
                <strong>{item.selected_answer}</strong>
              </p>

              {!item.is_correct && (
                <p>
                  Correct answer:{" "}
                  <strong>{item.correct_answer}</strong>
                </p>
              )}

              <div className="quiz-explanation">
                <strong>Explanation</strong>
                <p>{item.explanation}</p>
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (questions.length > 0) {
    return (
      <div className="quiz-page">
        <div className="quiz-heading">
          <div>
            <span className="eyebrow">DIAGNOSTIC ASSESSMENT</span>
            <h2>{selectedTopic?.name || "Your Quiz"}</h2>
            <p>
              Select one answer for every question and submit when finished.
            </p>
          </div>
          <div className="quiz-difficulty">{difficulty}</div>
        </div>

        <div className="quiz-progress-card">
          <div>
            <strong>
              {Object.keys(answers).length} / {questions.length}
            </strong>
            <span>Questions answered</span>
          </div>
          <div className="quiz-progress-track">
            <div
              style={{
                width: `${
                  (Object.keys(answers).length / questions.length) * 100
                }%`,
              }}
            />
          </div>
        </div>

        {error && (
          <div className="quiz-error">
            <AlertCircle size={18} /> {error}
          </div>
        )}

        <div className="quiz-question-list">
          {questions.map((question, index) => (
            <div className="quiz-question-card" key={question.question_id}>
              <div className="quiz-question-number">
                <span>QUESTION {index + 1}</span>
                <span>{difficulty.toUpperCase()}</span>
              </div>

              <h3>{question.question}</h3>

              <div className="quiz-options">
                {Object.entries(question.options).map(([key, value]) => (
                  <button
                    type="button"
                    key={key}
                    className={`quiz-option ${
                      answers[question.question_id] === key
                        ? "selected"
                        : ""
                    }`}
                    onClick={() => handleAnswer(question.question_id, key)}
                  >
                    <span className="quiz-option-letter">{key}</span>
                    <span>{value}</span>
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>

        <div className="quiz-submit-area">
          <span>
            {questions.length - Object.keys(answers).length} unanswered
          </span>

          <button
            className="quiz-primary-button"
            onClick={handleSubmit}
            disabled={
              submitting ||
              Object.keys(answers).length !== questions.length
            }
          >
            {submitting ? (
              <>
                <LoaderCircle className="spin" size={17} />
                Submitting...
              </>
            ) : (
              <>
                <Send size={17} />
                Submit Quiz
              </>
            )}
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="quiz-page">
      <div className="quiz-heading">
        <div>
          <span className="eyebrow">TEST YOUR KNOWLEDGE</span>
          <h2>Diagnostic Quiz</h2>
          <p>
            Generate a topic-based assessment using your uploaded study
            materials.
          </p>
        </div>
        <div className="quiz-heading-icon">
          <CircleHelp size={32} />
        </div>
      </div>

      {error && (
        <div className="quiz-error">
          <AlertCircle size={18} /> {error}
        </div>
      )}

      {topics.length === 0 ? (
        <div className="quiz-empty-card">
          <BookOpen size={34} />
          <h3>No topics available</h3>
          <p>
            Upload a syllabus and generate your topic map before starting
            a diagnostic quiz.
          </p>
        </div>
      ) : (
        <form className="quiz-setup-card" onSubmit={handleGenerate}>
          <div className="quiz-setup-heading">
            <h3>Configure your assessment</h3>
            <p>Choose the topic and assessment difficulty.</p>
          </div>

          <div className="quiz-form-group">
            <label htmlFor="quiz-topic">Select Topic</label>
            <select
              id="quiz-topic"
              value={topicId}
              onChange={(event) => setTopicId(event.target.value)}
              required
            >
              {topics.map((topic) => (
                <option key={topic.id} value={topic.id}>
                  {topic.name}
                </option>
              ))}
            </select>
          </div>

          <div className="quiz-form-grid">
            <div className="quiz-form-group">
              <label htmlFor="quiz-difficulty">Difficulty</label>
              <select
                id="quiz-difficulty"
                value={difficulty}
                onChange={(event) => setDifficulty(event.target.value)}
              >
                <option value="easy">Easy</option>
                <option value="medium">Medium</option>
                <option value="hard">Hard</option>
              </select>
            </div>

            <div className="quiz-form-group">
              <label htmlFor="quiz-count">Number of Questions</label>
              <select
                id="quiz-count"
                value={count}
                onChange={(event) => setCount(Number(event.target.value))}
              >
                <option value={5}>5 Questions</option>
                <option value={10}>10 Questions</option>
                <option value={15}>15 Questions</option>
                <option value={20}>20 Questions</option>
              </select>
            </div>
          </div>

          <div className="quiz-info-note">
            <BookOpen size={18} />
            <span>
              Questions are generated using your uploaded study notes and
              past-paper materials.
            </span>
          </div>

          <button
            className="quiz-primary-button quiz-generate-button"
            type="submit"
            disabled={generating || !topicId}
          >
            {generating ? (
              <>
                <LoaderCircle className="spin" size={18} />
                Generating questions...
              </>
            ) : (
              "Generate Diagnostic Quiz"
            )}
          </button>
        </form>
      )}
    </div>
  );
}

export default DiagnosticQuiz;
