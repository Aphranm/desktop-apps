package model;

public class EmergencyFault extends FaultTicket {
    private int responseTargetHours;

    public EmergencyFault(String id, String location, String category, int priority,
                          String status, String description, int responseTargetHours) {
        super(id, location, category, priority, status, description);
        setResponseTargetHours(responseTargetHours);
    }

    public int getResponseTargetHours() {
        return responseTargetHours;
    }

    public void setResponseTargetHours(int responseTargetHours) {
        if (responseTargetHours <= 0) {
            throw new IllegalArgumentException("Response SLA target (hours) must be a positive integer.");
        }
        this.responseTargetHours = responseTargetHours;
    }

    @Override
    public String getFaultCategoryType() {
        return "Emergency";
    }

    @Override
    public String getHandlingSummary() {
        return "SLA: " + responseTargetHours + "h";
    }
}
