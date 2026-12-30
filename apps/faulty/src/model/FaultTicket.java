package model;

public abstract class FaultTicket implements Identifiable {
    private String id;
    private String location;
    private String category;
    private int priority;
    private String status;
    private String description;

    public FaultTicket(String id, String location, String category, int priority, String status, String description) {
        setId(id);
        setLocation(location);
        setCategory(category);
        setPriority(priority);
        setStatus(status);
        setDescription(description);
    }

    @Override
    public String getId() {
        return id;
    }

    public void setId(String id) {
        if (id == null || id.trim().isEmpty()) {
            throw new IllegalArgumentException("Ticket ID is required.");
        }
        this.id = id.trim();
    }

    public String getLocation() {
        return location;
    }

    public void setLocation(String location) {
        if (location == null || location.trim().isEmpty()) {
            throw new IllegalArgumentException("Building/Room Location is required.");
        }
        this.location = location.trim();
    }

    public String getCategory() {
        return category;
    }

    public void setCategory(String category) {
        if (category == null || category.trim().isEmpty()) {
            throw new IllegalArgumentException("Fault Category is required.");
        }
        this.category = category.trim();
    }

    public int getPriority() {
        return priority;
    }

    public void setPriority(int priority) {
        if (priority <= 0) {
            throw new IllegalArgumentException("Priority must be a positive integer.");
        }
        this.priority = priority;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        if (status == null || status.trim().isEmpty()) {
            throw new IllegalArgumentException("Status is required.");
        }
        this.status = status.trim();
    }

    public String getDescription() {
        return description;
    }

    public void setDescription(String description) {
        if (description == null || description.trim().isEmpty()) {
            throw new IllegalArgumentException("Description is required.");
        }
        this.description = description.trim();
    }

    public abstract String getFaultCategoryType();

    public abstract String getHandlingSummary();
}
