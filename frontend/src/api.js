
import axios from "axios";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "http://127.0.0.1:8000",
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("gapfinder_token");

  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }

  return config;
});

export const loginStudent = async (username, password) => {
  const response = await api.post("/auth/login", {
    username,
    password,
  });

  localStorage.setItem("gapfinder_token", response.data.access_token);
  localStorage.setItem(
    "gapfinder_student",
    JSON.stringify({
      id: response.data.student_id,
      username: response.data.username,
    })
  );

  return response.data;
};

export const logoutStudent = () => {
  localStorage.removeItem("gapfinder_token");
  localStorage.removeItem("gapfinder_student");
};

export const getAnalysis = async () => {
  const response = await api.get("/quiz/analysis");
  return response.data.analysis;
};

export const getQuizHistory = async () => {
  const response = await api.get("/quiz/history");
  return response.data;
};

export const getTopics = async () => {
  const response = await api.get("/topics/");
  return response.data;
};

export const generateTopics = async () => {
  const response = await api.post("/topics/generate");
  return response.data;
};

export const uploadDocument = async (file, docType) => {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("doc_type", docType);

  const response = await api.post("/documents/upload", formData);
  return response.data;
};

export const searchDocuments = async (query, docType = null, topK = 4) => {
  const response = await api.get("/documents/search", {
    params: {
      query,
      doc_type: docType || undefined,
      top_k: topK,
    },
  });

  return response.data;
};

export const generateQuiz = async (quizData) => {
  const response = await api.post("/quiz/generate", quizData);
  return response.data;
};

export const submitQuiz = async (submissionData) => {
  const response = await api.post("/quiz/submit", submissionData);
  return response.data;
};

export default api;
