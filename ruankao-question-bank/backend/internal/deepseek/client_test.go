package deepseek

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"ruankao-question-bank/backend/internal/domain"
)

func TestClientExplainUsesDeepSeekChatCompletions(t *testing.T) {
	var received map[string]any
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/chat/completions" {
			t.Fatalf("path = %q", r.URL.Path)
		}
		if got := r.Header.Get("Authorization"); got != "Bearer test-key" {
			t.Fatalf("authorization = %q", got)
		}
		if err := json.NewDecoder(r.Body).Decode(&received); err != nil {
			t.Fatal(err)
		}
		w.Header().Set("Content-Type", "application/json")
		_, _ = w.Write([]byte(`{"choices":[{"message":{"role":"assistant","content":"【考点定位】\n本题考查 CBAM。"}}]}`))
	}))
	defer server.Close()

	client := New(server.URL, "test-key", "deepseek-v4-flash", time.Second)
	content, err := client.Explain(context.Background(), domain.Question{
		ID: "q1", Stem: "CBAM 主要关注什么？",
		Options:  map[string]string{"A": "成本收益", "B": "代码风格"},
		Answer:   "A",
		Analysis: "CBAM 是基于成本收益的架构分析方法。",
	})
	if err != nil {
		t.Fatal(err)
	}
	if content != "【考点定位】\n本题考查 CBAM。" {
		t.Fatalf("content = %q", content)
	}
	if received["model"] != "deepseek-v4-flash" {
		t.Fatalf("model = %#v", received["model"])
	}
	thinking, ok := received["thinking"].(map[string]any)
	if !ok || thinking["type"] != "disabled" {
		t.Fatalf("thinking = %#v", received["thinking"])
	}
	messages, ok := received["messages"].([]any)
	if !ok || len(messages) != 2 {
		t.Fatalf("messages = %#v", received["messages"])
	}
	userMessage := messages[1].(map[string]any)["content"].(string)
	for _, expected := range []string{"CBAM 主要关注什么", "A. 成本收益", "正确答案：A"} {
		if !strings.Contains(userMessage, expected) {
			t.Fatalf("user prompt missing %q: %s", expected, userMessage)
		}
	}
}

func TestClientExplainReturnsProviderStatusWithoutLeakingCredentials(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		http.Error(w, `{"error":{"message":"rate limited"}}`, http.StatusTooManyRequests)
	}))
	defer server.Close()

	_, err := New(server.URL, "private-key", "deepseek-v4-flash", time.Second).Explain(
		context.Background(),
		domain.Question{Stem: "test", Options: map[string]string{"A": "one"}, Answer: "A"},
	)
	if err == nil || !strings.Contains(err.Error(), "429") {
		t.Fatalf("error = %v", err)
	}
	if strings.Contains(err.Error(), "private-key") {
		t.Fatalf("error leaked credentials: %v", err)
	}
}

func TestClientEnrichParsesAndNormalizesStructuredContent(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var received map[string]any
		if err := json.NewDecoder(r.Body).Decode(&received); err != nil {
			t.Fatal(err)
		}
		messages := received["messages"].([]any)
		userPrompt := messages[1].(map[string]any)["content"].(string)
		if !strings.Contains(userPrompt, "已有英文知识点") {
			t.Fatalf("enrichment prompt is missing existing English knowledge: %s", userPrompt)
		}
		content := `{
		  "displayTopic":"计算机网络 / 曼彻斯特编码",
		  "recallCue":"找出曼彻斯特编码的固定跳变",
		  "answerSummary":"中点跳变可以帮助接收端恢复时钟。",
		  "codexAnalysisZh":{
		    "考点定位":"本题考查线路编码与时钟恢复之间的关系。",
		    "逐项判断":[
		      {"key":"D","text":"定比码改善跳变密度，但不是本题的典型自同步编码。"},
		      {"key":"B","text":"不归零码可能长时间不跳变，时钟恢复能力不足。"},
		      {"key":"A","text":"归零码会回到零电平，但不是教材中的典型答案。"},
		      {"key":"C","text":"曼彻斯特编码在每个比特中点强制跳变，因此正确。"}
		    ],
		    "解题思路":"看到自同步时，寻找每个码元内部固定发生的跳变。",
		    "易错点":"不要把增加跳变密度与每比特固定中点跳变混为一谈。",
		    "延伸知识":"工程中接收端可利用稳定跳变完成时钟恢复和采样。"
		  },
		  "technicalNotesEn":[
		    {"heading":"Core concept","body":"Manchester coding places a mandatory transition in the middle of every bit cell, allowing timing recovery from the data waveform."},
		    {"heading":"Engineering context","body":"A receiver can use the regular transition as a timing event, although the encoding consumes more signaling bandwidth than NRZ."},
		    {"heading":"Exam contrast","body":"NRZ may remain unchanged across repeated bits, while balanced block codes only improve transition density rather than forcing one transition per bit."}
		  ],
		  "englishTerms":["clock recovery","mid-bit transition","bit cell"],
		  "references":[],
		  "qualityNote":""
		}`
		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(map[string]any{
			"choices": []any{map[string]any{
				"message": map[string]any{
					"role":    "assistant",
					"content": "```json\n" + content + "\n```",
				},
			}},
		})
	}))
	defer server.Close()

	client := New(server.URL, "test-key", "deepseek-v4-flash", time.Second)
	enrichment, err := client.Enrich(context.Background(), domain.Question{
		ID: "q1", Topic: "计算机网络 / 曼彻斯特编码",
		Stem: "哪一种编码具有自同步能力？",
		Options: map[string]string{
			"A": "归零码", "B": "不归零码", "C": "曼彻斯特编码", "D": "定比码",
		},
		Answer: "C", Verified: true,
		Analysis:    "曼彻斯特编码在比特中点强制跳变。",
		KnowledgeEn: "A mid-bit transition enables clock recovery.",
	})
	if err != nil {
		t.Fatal(err)
	}
	if enrichment.DisplayTopic != "计算机网络 / 核心概念辨析" {
		t.Fatalf("display topic leaked answer: %q", enrichment.DisplayTopic)
	}
	if strings.Contains(enrichment.RecallCue, "曼彻斯特编码") {
		t.Fatalf("recall cue leaked answer: %q", enrichment.RecallCue)
	}
	if got := enrichment.CodexAnalysisZh.Options[0].Key; got != "A" {
		t.Fatalf("option judgments were not normalized: %q", got)
	}
	if enrichment.AnalysisMeta != "deepseek-v4-flash · structured enrichment v6" {
		t.Fatalf("analysis meta = %q", enrichment.AnalysisMeta)
	}
}

func TestClientEnrichRejectsIncompleteStructuredContent(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		_, _ = w.Write([]byte(`{"choices":[{"message":{"role":"assistant","content":"{\"displayTopic\":\"too short\"}"}}]}`))
	}))
	defer server.Close()

	_, err := New(server.URL, "test-key", "deepseek-v4-flash", time.Second).Enrich(
		context.Background(),
		domain.Question{
			ID: "q1", Stem: "test",
			Options: map[string]string{"A": "one", "B": "two", "C": "three", "D": "four"},
			Answer:  "A",
		},
	)
	if err == nil || !strings.Contains(err.Error(), "structured enrichment field") {
		t.Fatalf("error = %v", err)
	}
}
