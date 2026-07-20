package domain

type Source struct {
	ID               string `json:"source_id"`
	Year             int    `json:"year"`
	Season           string `json:"season"`
	Subject          string `json:"subject"`
	IsRecall         bool   `json:"is_recall"`
	IsAuthenticExam  bool   `json:"is_authentic_exam"`
	SourceLabel      string `json:"source_label"`
	VerificationNote string `json:"verification_note"`
	Canonical        bool   `json:"canonical"`
	RelativePath     string `json:"relative_path"`
	AbsolutePath     string `json:"absolute_path"`
	FileName         string `json:"file_name"`
	PageCount        int    `json:"page_count"`
	SizeBytes        int64  `json:"size_bytes"`
}

type DataStatus struct {
	Sources          int `json:"sources"`
	CanonicalSources int `json:"canonicalSources"`
	Drafts           int `json:"drafts"`
	ReadyQuestions   int `json:"readyQuestions"`
	Attempts         int `json:"attempts"`
	Favorites        int `json:"favorites"`
}
