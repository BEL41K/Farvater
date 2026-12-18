package lease;

public record Decision(long id, Status status, int score, Grade grade, int rateBp,
                       long financed, long buyout, long payment, long totalInterest) {
}
