package lease;

/** Грузовик. */
public final class Truck extends Vehicle {
    public Truck(long price) {
        super(price);
    }

    @Override
    public int liquidity() {
        return 5;
    }

    @Override
    public int buyoutPercent() {
        return 5;
    }
}
