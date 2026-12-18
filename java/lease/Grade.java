package lease;

/** Класс клиента: порог балла и надбавка к базовой ставке. Порядок констант важен. */
public enum Grade {
    A(70, 0), B(50, 200), C(35, 450), D(0, 0);

    private final int threshold;
    private final int markupBp;

    Grade(int threshold, int markupBp) {
        this.threshold = threshold;
        this.markupBp = markupBp;
    }

    public int markupBp() {
        return markupBp;
    }

    public static Grade of(int score) {
        for (Grade grade : values()) {
            if (score >= grade.threshold) {
                return grade;
            }
        }
        throw new IllegalArgumentException("Балл не может быть отрицательным");
    }
}
