package domain

import (
	"errors"
	"math"
	"math/rand"
	"sort"
	"strconv"
	"strings"
	"time"
)

const PracticeQuestionCount = 50

const (
	PracticeModeDefault = "default"
	PracticeModeTopic   = "topic"
	PracticeModeYear    = "year"
	PracticeModeCustom  = "custom"

	PracticeProfileBalanced = "balanced"
	PracticeProfileUnseen   = "unseen"
	PracticeProfileReview   = "review"
	PracticeProfileRandom   = "random"
)

type PracticeCriteria struct {
	Mode         string `json:"mode"`
	Profile      string `json:"profile"`
	Year         int    `json:"year,omitempty"`
	Topic        string `json:"topic,omitempty"`
	RecallOnly   bool   `json:"recallOnly"`
	FavoriteOnly bool   `json:"favoriteOnly"`
}

func (criteria PracticeCriteria) Normalize() (PracticeCriteria, error) {
	criteria.Mode = strings.TrimSpace(criteria.Mode)
	criteria.Profile = strings.TrimSpace(criteria.Profile)
	criteria.Topic = strings.TrimSpace(criteria.Topic)
	if criteria.Mode == "" {
		criteria.Mode = PracticeModeDefault
	}
	if criteria.Profile == "" {
		criteria.Profile = PracticeProfileBalanced
	}
	switch criteria.Mode {
	case PracticeModeDefault:
		criteria.Year = 0
		criteria.Topic = ""
		criteria.RecallOnly = false
		criteria.FavoriteOnly = false
	case PracticeModeTopic:
		if criteria.Topic == "" {
			return PracticeCriteria{}, errors.New("topic is required")
		}
		criteria.Year = 0
	case PracticeModeYear:
		if criteria.Year < 2000 || criteria.Year > 2100 {
			return PracticeCriteria{}, errors.New("valid year is required")
		}
		criteria.Topic = ""
	case PracticeModeCustom:
	default:
		return PracticeCriteria{}, errors.New("invalid practice mode")
	}
	switch criteria.Profile {
	case PracticeProfileBalanced, PracticeProfileUnseen, PracticeProfileReview, PracticeProfileRandom:
	default:
		return PracticeCriteria{}, errors.New("invalid practice profile")
	}
	return criteria, nil
}

type PracticeTopic struct {
	Name  string `json:"name"`
	Count int    `json:"count"`
}

type PracticeMeta struct {
	Years    []int           `json:"years"`
	Topics   []PracticeTopic `json:"topics"`
	Profiles []string        `json:"profiles"`
	Count    int             `json:"questionCount"`
}

type PracticeCandidate struct {
	Question          Question
	AttemptCount      int
	WrongCount        int
	HasLastAttempt    bool
	LastCorrect       bool
	LastRating        string
	LastAnsweredAt    time.Time
	RecentSessionHits int
}

func (candidate PracticeCandidate) Weak() bool {
	return candidate.AttemptCount > 0 &&
		(!candidate.LastCorrect || candidate.LastRating == "again" || candidate.LastRating == "hard")
}

type PracticeSelection struct {
	Candidates    []PracticeCandidate
	FallbackCount int
}

func GeneratePracticeSelection(all []PracticeCandidate, input PracticeCriteria, seed int64) (PracticeSelection, error) {
	criteria, err := input.Normalize()
	if err != nil {
		return PracticeSelection{}, err
	}
	if len(all) < PracticeQuestionCount {
		return PracticeSelection{}, errors.New("not enough questions")
	}
	rng := rand.New(rand.NewSource(seed))
	preferred := make([]PracticeCandidate, 0, len(all))
	for _, candidate := range all {
		if matchesPracticeCriteria(candidate, criteria) {
			preferred = append(preferred, candidate)
		}
	}

	selected := choosePracticeCandidates(preferred, PracticeQuestionCount, criteria.Profile, rng)
	fallbackCount := 0
	if len(selected) < PracticeQuestionCount {
		used := make(map[string]bool, len(selected))
		for _, candidate := range selected {
			used[candidate.Question.ID] = true
		}
		fallback := make([]PracticeCandidate, 0, len(all)-len(selected))
		for _, candidate := range all {
			if !used[candidate.Question.ID] {
				fallback = append(fallback, candidate)
			}
		}
		needed := PracticeQuestionCount - len(selected)
		selected = append(selected, choosePracticeCandidates(fallback, needed, criteria.Profile, rng)...)
		fallbackCount = needed
	}
	diversifyPracticeOrder(selected, criteria.Mode, rng)
	return PracticeSelection{Candidates: selected, FallbackCount: fallbackCount}, nil
}

func matchesPracticeCriteria(candidate PracticeCandidate, criteria PracticeCriteria) bool {
	question := candidate.Question
	if criteria.RecallOnly && !question.IsRecall {
		return false
	}
	if criteria.FavoriteOnly && !question.Favorite {
		return false
	}
	switch criteria.Mode {
	case PracticeModeTopic:
		return question.Topic == criteria.Topic
	case PracticeModeYear:
		return question.Year == criteria.Year
	case PracticeModeCustom:
		return (criteria.Year == 0 || question.Year == criteria.Year) &&
			(criteria.Topic == "" || question.Topic == criteria.Topic)
	default:
		return true
	}
}

func choosePracticeCandidates(pool []PracticeCandidate, count int, profile string, rng *rand.Rand) []PracticeCandidate {
	if count <= 0 || len(pool) == 0 {
		return nil
	}
	if count > len(pool) {
		count = len(pool)
	}
	if profile == PracticeProfileRandom {
		shuffled := append([]PracticeCandidate(nil), pool...)
		rng.Shuffle(len(shuffled), func(i, j int) { shuffled[i], shuffled[j] = shuffled[j], shuffled[i] })
		return shuffled[:count]
	}

	unseen := make([]PracticeCandidate, 0)
	weak := make([]PracticeCandidate, 0)
	reviewed := make([]PracticeCandidate, 0)
	for _, candidate := range pool {
		switch {
		case candidate.AttemptCount == 0:
			unseen = append(unseen, candidate)
		case candidate.Weak():
			weak = append(weak, candidate)
		default:
			reviewed = append(reviewed, candidate)
		}
	}
	sortPracticeBucket(unseen, rng)
	sortPracticeBucket(weak, rng)
	sortPracticeBucket(reviewed, rng)

	unseenPercent, weakPercent := 70, 20
	switch profile {
	case PracticeProfileUnseen:
		unseenPercent, weakPercent = 85, 10
	case PracticeProfileReview:
		unseenPercent, weakPercent = 35, 50
	}
	unseenTarget := int(math.Round(float64(count*unseenPercent) / 100))
	weakTarget := int(math.Round(float64(count*weakPercent) / 100))
	if unseenTarget+weakTarget > count {
		weakTarget = count - unseenTarget
	}
	reviewedTarget := count - unseenTarget - weakTarget

	selected := make([]PracticeCandidate, 0, count)
	selected = append(selected, takePracticeCandidates(&unseen, unseenTarget)...)
	selected = append(selected, takePracticeCandidates(&weak, weakTarget)...)
	selected = append(selected, takePracticeCandidates(&reviewed, reviewedTarget)...)

	remaining := append(append(unseen, weak...), reviewed...)
	sortPracticeBucket(remaining, rng)
	if needed := count - len(selected); needed > 0 {
		selected = append(selected, remaining[:min(needed, len(remaining))]...)
	}
	return selected
}

func takePracticeCandidates(bucket *[]PracticeCandidate, count int) []PracticeCandidate {
	if count > len(*bucket) {
		count = len(*bucket)
	}
	taken := append([]PracticeCandidate(nil), (*bucket)[:count]...)
	*bucket = (*bucket)[count:]
	return taken
}

func sortPracticeBucket(candidates []PracticeCandidate, rng *rand.Rand) {
	type ranked struct {
		candidate PracticeCandidate
		score     float64
	}
	rankedCandidates := make([]ranked, len(candidates))
	now := time.Now()
	for index, candidate := range candidates {
		score := rng.Float64() * 100
		if candidate.AttemptCount > 0 {
			score += float64(candidate.WrongCount) / float64(candidate.AttemptCount) * 35
		}
		switch candidate.LastRating {
		case "again":
			score += 35
		case "hard":
			score += 20
		case "good":
			score += 5
		}
		if !candidate.LastAnsweredAt.IsZero() {
			score += math.Min(now.Sub(candidate.LastAnsweredAt).Hours()/24, 30)
		}
		score -= float64(candidate.RecentSessionHits * 180)
		rankedCandidates[index] = ranked{candidate: candidate, score: score}
	}
	sort.SliceStable(rankedCandidates, func(i, j int) bool {
		return rankedCandidates[i].score > rankedCandidates[j].score
	})
	for index := range candidates {
		candidates[index] = rankedCandidates[index].candidate
	}
}

func diversifyPracticeOrder(candidates []PracticeCandidate, mode string, rng *rand.Rand) {
	rng.Shuffle(len(candidates), func(i, j int) { candidates[i], candidates[j] = candidates[j], candidates[i] })
	key := func(candidate PracticeCandidate) string {
		if mode == PracticeModeTopic {
			return candidate.Question.Season + ":" + strconv.Itoa(candidate.Question.Year)
		}
		return candidate.Question.Topic
	}
	for index := 3; index < len(candidates); index++ {
		currentKey := key(candidates[index])
		if currentKey == "" ||
			key(candidates[index-1]) != currentKey ||
			key(candidates[index-2]) != currentKey ||
			key(candidates[index-3]) != currentKey {
			continue
		}
		for replacement := index + 1; replacement < len(candidates); replacement++ {
			if key(candidates[replacement]) != currentKey {
				candidates[index], candidates[replacement] = candidates[replacement], candidates[index]
				break
			}
		}
	}
}

type PracticeSessionItem struct {
	Position       int            `json:"position"`
	Question       PublicQuestion `json:"question"`
	SeenBefore     bool           `json:"seenBefore"`
	AttemptCount   int            `json:"attemptCount"`
	SessionAttempt *AttemptResult `json:"sessionAttempt,omitempty"`
}

type PracticeSession struct {
	ID            int64                 `json:"id"`
	Criteria      PracticeCriteria      `json:"criteria"`
	RandomSeed    int64                 `json:"randomSeed"`
	QuestionCount int                   `json:"questionCount"`
	FallbackCount int                   `json:"fallbackCount"`
	CurrentIndex  int                   `json:"currentIndex"`
	Items         []PracticeSessionItem `json:"items"`
	CreatedAt     time.Time             `json:"createdAt"`
	UpdatedAt     time.Time             `json:"updatedAt"`
}
