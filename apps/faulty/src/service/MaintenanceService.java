package service;

import javafx.collections.FXCollections;
import javafx.collections.ObservableList;
import model.EmergencyFault;
import model.FaultTicket;
import model.StandardFault;

import java.util.List;
import java.util.stream.Collectors;

public class MaintenanceService {
    private final ObservableList<FaultTicket> tickets = FXCollections.observableArrayList();

    public ObservableList<FaultTicket> getTickets() {
        return tickets;
    }

    public FaultTicket createFaultObject(String id, String location, String category, String faultType,
                                         int priority, String status, String description, String handlingDetail) {
        String cleanId = validateRequired(id, "Ticket ID");
        String cleanLocation = validateRequired(location, "Location");
        String cleanCategory = validateRequired(category, "Category");
        String cleanType = validateRequired(faultType, "Fault Type");
        String cleanStatus = validateRequired(status, "Status");
        String cleanDescription = validateRequired(description, "Description");

        if (priority <= 0) {
            throw new IllegalArgumentException("Priority must be a positive number (> 0).");
        }

        if ("Emergency".equalsIgnoreCase(cleanType)) {
            int slaHours = parsePositiveInt(handlingDetail, "Response SLA (hours)");
            return new EmergencyFault(cleanId, cleanLocation, cleanCategory, priority, cleanStatus, cleanDescription, slaHours);
        } else if ("Standard".equalsIgnoreCase(cleanType)) {
            return new StandardFault(cleanId, cleanLocation, cleanCategory, priority, cleanStatus, cleanDescription, handlingDetail);
        } else {
            throw new IllegalArgumentException("Unsupported fault type: " + cleanType);
        }
    }

    public void addFault(FaultTicket ticket) {
        if (ticket == null) {
            throw new IllegalArgumentException("Fault ticket cannot be null.");
        }
        boolean duplicate = tickets.stream()
                .anyMatch(existing -> existing.getId().equalsIgnoreCase(ticket.getId()));
        if (duplicate) {
            throw new IllegalArgumentException("Ticket ID '" + ticket.getId() + "' already exists.");
        }
        tickets.add(ticket);
    }

    public void updateFault(FaultTicket existing, String location, String category, String faultType,
                            int priority, String status, String description, String handlingDetail) {
        if (existing == null) {
            throw new IllegalArgumentException("Please select a fault ticket to update.");
        }

        String cleanLocation = validateRequired(location, "Location");
        String cleanCategory = validateRequired(category, "Category");
        String cleanType = validateRequired(faultType, "Fault Type");
        String cleanStatus = validateRequired(status, "Status");
        String cleanDescription = validateRequired(description, "Description");

        if (priority <= 0) {
            throw new IllegalArgumentException("Priority must be a positive number (> 0).");
        }

        FaultTicket replacement = createFaultObject(
                existing.getId(), cleanLocation, cleanCategory, cleanType,
                priority, cleanStatus, cleanDescription, handlingDetail
        );

        int index = tickets.indexOf(existing);
        if (index >= 0) {
            tickets.set(index, replacement);
        }
    }

    public void deleteFault(FaultTicket ticket) {
        if (ticket == null) {
            throw new IllegalArgumentException("Please select a fault ticket to delete.");
        }
        tickets.remove(ticket);
    }

    public List<FaultTicket> filterFaults(String keyword, String statusFilter, String categoryFilter, boolean openOrEmergencyOnly) {
        String lowerKeyword = (keyword == null) ? "" : keyword.trim().toLowerCase();

        return tickets.stream()
                .filter(t -> {
                    if (lowerKeyword.isEmpty()) return true;
                    return t.getId().toLowerCase().contains(lowerKeyword)
                            || t.getLocation().toLowerCase().contains(lowerKeyword)
                            || t.getDescription().toLowerCase().contains(lowerKeyword)
                            || t.getCategory().toLowerCase().contains(lowerKeyword)
                            || t.getHandlingSummary().toLowerCase().contains(lowerKeyword);
                })
                .filter(t -> {
                    if (statusFilter == null || statusFilter.isBlank() || "All".equalsIgnoreCase(statusFilter)) {
                        return true;
                    }
                    return t.getStatus().equalsIgnoreCase(statusFilter);
                })
                .filter(t -> {
                    if (categoryFilter == null || categoryFilter.isBlank() || "All".equalsIgnoreCase(categoryFilter)) {
                        return true;
                    }
                    return t.getCategory().equalsIgnoreCase(categoryFilter);
                })
                .filter(t -> {
                    if (!openOrEmergencyOnly) return true;
                    boolean isOpenOrInProgress = "Open".equalsIgnoreCase(t.getStatus())
                            || "In Progress".equalsIgnoreCase(t.getStatus());
                    boolean isEmergency = "Emergency".equalsIgnoreCase(t.getFaultCategoryType());
                    return isOpenOrInProgress || isEmergency;
                })
                .collect(Collectors.toList());
    }

    public long getTotalCount() {
        return tickets.size();
    }

    public long getOpenCount() {
        return tickets.stream()
                .filter(t -> "Open".equalsIgnoreCase(t.getStatus()) || "In Progress".equalsIgnoreCase(t.getStatus()))
                .count();
    }

    public long getResolvedCount() {
        return tickets.stream()
                .filter(t -> "Resolved".equalsIgnoreCase(t.getStatus()))
                .count();
    }

    public static int parsePositiveInt(String rawValue, String fieldName) {
        if (rawValue == null || rawValue.trim().isEmpty()) {
            throw new IllegalArgumentException(fieldName + " must be a valid positive number.");
        }
        try {
            int parsed = Integer.parseInt(rawValue.trim());
            if (parsed <= 0) {
                throw new IllegalArgumentException(fieldName + " must be greater than 0.");
            }
            return parsed;
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(fieldName + " must be a valid positive number.");
        }
    }

    private String validateRequired(String value, String fieldName) {
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalArgumentException(fieldName + " is required.");
        }
        return value.trim();
    }
}
