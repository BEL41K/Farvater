package lease;

public final class VehicleFactory {
    private VehicleFactory() {
    }

    public static Vehicle create(String category, long price) {
        return switch (category) {
            case "TRUCK" -> new Truck(price);
            case "VAN" -> new Van(price);
            case "BUS" -> new Bus(price);
            case "SPECIAL" -> new SpecialVehicle(price);
            default -> throw new IllegalArgumentException("Неизвестная категория: " + category);
        };
    }
}
