package mysqlstore

import (
	"reflect"
	"testing"

	"ruankao-question-bank/backend/internal/domain"
)

func TestRetractedQuestionIDsReturnsDraftOnlyIDs(t *testing.T) {
	drafts := []domain.Question{{ID: "keep"}, {ID: "retract"}}
	questions := []domain.Question{{ID: "keep"}}

	got := retractedQuestionIDs(drafts, questions)
	want := []string{"retract"}
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("retractedQuestionIDs() = %v, want %v", got, want)
	}
}
