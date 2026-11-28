
import { useState } from "react";
import {
  FileText,
  Upload,
  Search,
  BookOpen,
  FileCheck,
  LoaderCircle,
  AlertCircle,
  CheckCircle2,
} from "lucide-react";

import {
  uploadDocument,
  searchDocuments,
} from "./api";

function Documents() {
  const [file, setFile] = useState(null);
  const [docType, setDocType] = useState("notes");
  const [uploading, setUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState(null);
  const [uploadError, setUploadError] = useState("");

  const [query, setQuery] = useState("");
  const [searchType, setSearchType] = useState("");
  const [searching, setSearching] = useState(false);
  const [searchResults, setSearchResults] = useState(null);
  const [searchError, setSearchError] = useState("");

  const handleUpload = async (event) => {
    event.preventDefault();

    if (!file) {
      setUploadError("Please select a PDF or TXT file.");
      return;
    }

    setUploading(true);
    setUploadError("");
    setUploadResult(null);

    try {
      const result = await uploadDocument(file, docType);
      setUploadResult(result);
      setFile(null);

      const fileInput = document.getElementById("document-file");
      if (fileInput) fileInput.value = "";
    } catch (error) {
      setUploadError(
        error.response?.data?.detail || "Document upload failed."
      );
    } finally {
      setUploading(false);
    }
  };

  const handleSearch = async (event) => {
    event.preventDefault();

    if (!query.trim()) {
      setSearchError("Enter a search query.");
      return;
    }

    setSearching(true);
    setSearchError("");
    setSearchResults(null);

    try {
      const result = await searchDocuments(query, searchType || null);
      setSearchResults(result);
    } catch (error) {
      setSearchError(
        error.response?.data?.detail || "Document search failed."
      );
    } finally {
      setSearching(false);
    }
  };

  return (
    <div className="page-content">
      <div className="page-heading">
        <div>
          <span className="eyebrow">STUDY MATERIALS</span>
          <h2>Documents</h2>
          <p>Upload learning materials and search their indexed content.</p>
        </div>
      </div>

      <div className="document-grid">
        <section className="panel document-panel">
          <div className="panel-heading">
            <div>
              <h3>Upload Document</h3>
              <p>Supported formats: PDF and TXT · Maximum 10 MB</p>
            </div>
            <Upload className="muted-icon" size={22} />
          </div>

          <form onSubmit={handleUpload}>
            <label className="field-label" htmlFor="document-type">
              Document category
            </label>

            <select
              id="document-type"
              value={docType}
              onChange={(event) => setDocType(event.target.value)}
              className="document-select"
            >
              <option value="syllabus">Syllabus</option>
              <option value="notes">Study Notes</option>
              <option value="past_paper">Past Papers</option>
            </select>

            <label className="field-label" htmlFor="document-file">
              Select file
            </label>

            <div className="upload-area">
              <FileText size={34} />
              <strong>
                {file ? file.name : "Choose a study document"}
              </strong>
              <span>PDF or TXT files only</span>

              <input
                id="document-file"
                type="file"
                accept=".pdf,.txt,application/pdf,text/plain"
                onChange={(event) =>
                  setFile(event.target.files?.[0] || null)
                }
              />
            </div>

            {uploadError && (
              <div className="document-error">
                <AlertCircle size={17} />
                {uploadError}
              </div>
            )}

            {uploadResult && (
              <div className="document-success">
                <CheckCircle2 size={18} />
                <div>
                  <strong>Document indexed successfully</strong>
                  <p>{uploadResult.filename}</p>
                  <p>
                    {uploadResult.chunks_stored} chunks stored
                  </p>
                </div>
              </div>
            )}

            <button
              type="submit"
              className="primary-button document-submit"
              disabled={uploading || !file}
            >
              {uploading ? (
                <>
                  <LoaderCircle className="spin" size={17} />
                  Processing document...
                </>
              ) : (
                <>
                  <Upload size={17} />
                  Upload and Index
                </>
              )}
            </button>
          </form>
        </section>

        <section className="panel document-panel">
          <div className="panel-heading">
            <div>
              <h3>Search Study Materials</h3>
              <p>Find relevant information in indexed documents.</p>
            </div>
            <Search className="muted-icon" size={22} />
          </div>

          <form onSubmit={handleSearch}>
            <label className="field-label" htmlFor="search-query">
              Search query
            </label>

            <input
              id="search-query"
              className="document-input"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Example: Explain DBMS normalization"
            />

            <label className="field-label" htmlFor="search-type">
              Filter by document type
            </label>

            <select
              id="search-type"
              className="document-select"
              value={searchType}
              onChange={(event) => setSearchType(event.target.value)}
            >
              <option value="">All document types</option>
              <option value="syllabus">Syllabus</option>
              <option value="notes">Study Notes</option>
              <option value="past_paper">Past Papers</option>
            </select>

            {searchError && (
              <div className="document-error">
                <AlertCircle size={17} />
                {searchError}
              </div>
            )}

            <button
              type="submit"
              className="primary-button document-submit"
              disabled={searching}
            >
              {searching ? (
                <>
                  <LoaderCircle className="spin" size={17} />
                  Searching...
                </>
              ) : (
                <>
                  <Search size={17} />
                  Search Documents
                </>
              )}
            </button>
          </form>

          {searchResults && (
            <div className="search-results">
              <h4>
                {searchResults.results_count} results found
              </h4>

              {searchResults.results.length === 0 ? (
                <p className="empty-state">
                  No matching content found.
                </p>
              ) : (
                searchResults.results.map((item, index) => (
                  <article
                    className="search-result"
                    key={`${item.filename}-${item.page}-${index}`}
                  >
                    <div className="result-heading">
                      <FileCheck size={17} />
                      <strong>{item.filename}</strong>
                    </div>

                    <div className="result-meta">
                      Page {item.page} · {item.doc_type}
                    </div>

                    <p>{item.content}</p>
                  </article>
                ))
              )}
            </div>
          )}
        </section>
      </div>

      <section className="document-info-grid">
        <div className="document-info-card">
          <BookOpen size={23} />
          <h4>Syllabus</h4>
          <p>Upload your syllabus to generate a structured topic map.</p>
        </div>

        <div className="document-info-card">
          <FileText size={23} />
          <h4>Study Notes</h4>
          <p>Index your notes for contextual search and quiz generation.</p>
        </div>

        <div className="document-info-card">
          <FileCheck size={23} />
          <h4>Past Papers</h4>
          <p>Use previous examination papers as quiz preparation material.</p>
        </div>
      </section>
    </div>
  );
}

export default Documents;
