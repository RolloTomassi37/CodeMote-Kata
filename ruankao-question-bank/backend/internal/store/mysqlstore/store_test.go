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

func TestSubjectiveAnswerJSONRoundTrip(t *testing.T) {
	want := domain.SubjectiveAnswer{
		Kind:      domain.ItemTypeCase,
		Responses: map[string]string{"q1": "仓库风格", "q2": "便于共享数据"},
	}
	payload, err := encodeSubjectiveJSON(want)
	if err != nil {
		t.Fatal(err)
	}
	var got domain.SubjectiveAnswer
	if err := decodeSubjectiveJSON(payload, &got); err != nil {
		t.Fatal(err)
	}
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("round trip = %#v, want %#v", got, want)
	}
}

func TestRetractedSubjectiveItemIDs(t *testing.T) {
	existing := []string{"case-1", "case-2", "essay-1"}
	incoming := []domain.SubjectiveItem{{ID: "case-2"}, {ID: "essay-1"}}

	got := retractedSubjectiveItemIDs(existing, incoming)
	want := []string{"case-1"}
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("retractedSubjectiveItemIDs() = %v, want %v", got, want)
	}
}
