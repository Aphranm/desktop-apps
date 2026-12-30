package model;

public class StandardFault extends FaultTicket {
    private String assignedTechnician;

    public StandardFault(String id, String location, String category, int priority,
                         String status, String description, String assignedTechnician) {
        super(id, location, category, priority, status, description);
        setAssignedTechnician(assignedTechnician);
    }

    public String getAssignedTechnician() {
        return assignedTechnician;
    }

    public void setAssignedTechnician(String assignedTechnician) {
        String trimmed = (assignedTechnician == null) ? "" : assignedTechnician.trim();
        this.assignedTechnician = trimmed.isEmpty() ? "Unassigned Technician" : trimmed;
    }

    @Override
    public String getFaultCategoryType() {
        return "Standard";
    }

    @Override
    public String getHandlingSummary() {
        return "Tech: " + assignedTechnician;
    }
}
