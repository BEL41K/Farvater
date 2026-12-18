package lease;

/** Спецтехника. */
public final class SpecialVehicle extends Vehicle {
    public SpecialVehicle(long price) {
        super(price);
    }

    @Override
    public int liquidity() {
        return 2;
    }

    @Override
    public int buyoutPercent() {
        return 1;
    }
}
