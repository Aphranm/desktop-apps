package ui;

import javafx.application.Application;
import javafx.collections.FXCollections;
import javafx.collections.ListChangeListener;
import javafx.collections.ObservableList;
import javafx.geometry.Insets;
import javafx.geometry.Pos;
import javafx.scene.Scene;
import javafx.scene.control.*;
import javafx.scene.control.cell.PropertyValueFactory;
import javafx.scene.layout.*;
import javafx.scene.text.Font;
import javafx.scene.text.FontWeight;
import javafx.stage.Stage;
import model.EmergencyFault;
import model.FaultTicket;
import model.StandardFault;
import service.MaintenanceService;

import java.net.URL;
import java.util.Optional;

public class FacilityFaultApp extends Application {

    private final MaintenanceService maintenanceService = new MaintenanceService();
    private final ObservableList<FaultTicket> filteredViewItems = FXCollections.observableArrayList();

    private TableView<FaultTicket> faultTable;
    private TextField idField;
    private TextField locationField;
    private ComboBox<String> categoryCombo;
    private ComboBox<String> faultTypeCombo;
    private TextField priorityField;
    private TextField handlingField;
    private Label handlingLabel;
    private ComboBox<String> statusCombo;
    private TextField descriptionField;

    private TextField searchField;
    private ComboBox<String> filterStatusCombo;
    private ComboBox<String> filterCategoryCombo;
    private CheckBox openEmergencyOnlyCheck;

    private Label totalCountLabel;
    private Label openCountLabel;
    private Label resolvedCountLabel;
    private Label statusBarLabel;

    public static void main(String[] args) {
        launch(args);
    }

    @Override
    public void start(Stage primaryStage) {
        primaryStage.setTitle("University Campus Facility Fault Reporting & Maintenance Tracking System");

        seedSampleData();

        BorderPane root = new BorderPane();
        root.setPadding(new Insets(16));
        root.setStyle("-fx-background-color: #f1f5f9;");

        root.setTop(buildHeaderSection());
        root.setLeft(buildFormSection());
        root.setCenter(buildCenterTableSection());
        root.setBottom(buildStatusBar());

        wireListenersAndFilters();
        refreshTableAndSummary("Ready. Loaded " + maintenanceService.getTotalCount() + " sample fault tickets.");

        Scene scene = new Scene(root, 1260, 720);
        attachStylesheetSafely(scene);

        primaryStage.setMinWidth(1040);
        primaryStage.setMinHeight(620);
        primaryStage.setScene(scene);
        primaryStage.show();
    }

    private void attachStylesheetSafely(Scene scene) {
        try {
            URL css = getClass().getResource("/ui/styles.css");
            if (css != null) {
                scene.getStylesheets().add(css.toExternalForm());
            }
        } catch (Exception ignored) {
            // Keep inline styling active on any resource error.
        }
    }

    private VBox buildHeaderSection() {
        Label titleLabel = new Label("Campus Facility Fault & Maintenance Desk");
        titleLabel.setFont(Font.font("System", FontWeight.BOLD, 22));
        titleLabel.setStyle("-fx-text-fill: #0f172a;");

        Label subtitleLabel = new Label("Track classroom, lab, dormitory, lighting, plumbing, and network faults across campus");
        subtitleLabel.setStyle("-fx-text-fill: #475569; -fx-font-size: 13px;");

        VBox titleBlock = new VBox(2, titleLabel, subtitleLabel);

        totalCountLabel = new Label("0");
        openCountLabel = new Label("0");
        resolvedCountLabel = new Label("0");

        HBox kpiRow = new HBox(12,
                createKpiCard("TOTAL FAULTS", totalCountLabel, "#1d4ed8", "#eff6ff"),
                createKpiCard("OPEN / IN PROGRESS", openCountLabel, "#b45309", "#fffbeb"),
                createKpiCard("RESOLVED", resolvedCountLabel, "#15803d", "#f0fdf4")
        );
        kpiRow.setAlignment(Pos.CENTER_RIGHT);

        Region spacer = new Region();
        HBox.setHgrow(spacer, Priority.ALWAYS);

        HBox topRow = new HBox(16, titleBlock, spacer, kpiRow);
        topRow.setAlignment(Pos.CENTER_LEFT);

        VBox headerBox = new VBox(topRow);
        headerBox.setPadding(new Insets(0, 0, 14, 0));
        return headerBox;
    }

    private VBox createKpiCard(String title, Label valueLabel, String accent, String bg) {
        Label caption = new Label(title);
        caption.setStyle("-fx-text-fill: #64748b; -fx-font-size: 10px; -fx-font-weight: bold;");

        valueLabel.setFont(Font.font("System", FontWeight.BOLD, 20));
        valueLabel.setStyle("-fx-text-fill: " + accent + ";");

        VBox card = new VBox(2, caption, valueLabel);
        card.setMinWidth(145);
        card.setPadding(new Insets(10, 16, 10, 16));
        card.setStyle(
                "-fx-background-color: " + bg + ";" +
                        "-fx-background-radius: 10;" +
                        "-fx-border-color: #cbd5e1;" +
                        "-fx-border-radius: 10;"
        );
        return card;
    }

    private VBox buildFormSection() {
        Label formTitle = new Label("Fault Ticket Details");
        formTitle.setFont(Font.font("System", FontWeight.BOLD, 15));
        formTitle.setStyle("-fx-text-fill: #0f172a;");

        Label formSub = new Label("Select a row to update or delete");
        formSub.setStyle("-fx-text-fill: #64748b; -fx-font-size: 11px;");

        GridPane grid = new GridPane();
        grid.setHgap(10);
        grid.setVgap(10);
        grid.setPadding(new Insets(10, 0, 14, 0));

        ColumnConstraints c0 = new ColumnConstraints();
        c0.setMinWidth(115);
        ColumnConstraints c1 = new ColumnConstraints();
        c1.setHgrow(Priority.ALWAYS);
        grid.getColumnConstraints().addAll(c0, c1);

        idField = createInputField("e.g., FLT-104");
        locationField = createInputField("e.g., Block B - Room 204");

        categoryCombo = new ComboBox<>(FXCollections.observableArrayList(
                "Electrical & Lighting", "Plumbing & HVAC", "Classroom & AV",
                "Network & IT", "Furniture & Structural", "Safety & Security"
        ));
        categoryCombo.getSelectionModel().selectFirst();
        categoryCombo.setMaxWidth(Double.MAX_VALUE);

        faultTypeCombo = new ComboBox<>(FXCollections.observableArrayList("Standard", "Emergency"));
        faultTypeCombo.getSelectionModel().selectFirst();
        faultTypeCombo.setMaxWidth(Double.MAX_VALUE);

        priorityField = createInputField("Positive integer (e.g., 1)");

        handlingLabel = new Label("Assigned Technician:");
        handlingLabel.setStyle("-fx-text-fill: #334155; -fx-font-weight: bold;");
        handlingField = createInputField("Technician name");

        statusCombo = new ComboBox<>(FXCollections.observableArrayList("Open", "In Progress", "Resolved"));
        statusCombo.getSelectionModel().selectFirst();
        statusCombo.setMaxWidth(Double.MAX_VALUE);

        descriptionField = createInputField("Describe the fault...");

        addRow(grid, 0, "Ticket ID *:", idField);
        addRow(grid, 1, "Location *:", locationField);
        addRow(grid, 2, "Category *:", categoryCombo);
        addRow(grid, 3, "Fault Type *:", faultTypeCombo);
        addRow(grid, 4, "Priority *:", priorityField);
        grid.add(handlingLabel, 0, 5);
        grid.add(handlingField, 1, 5);
        addRow(grid, 6, "Status *:", statusCombo);
        addRow(grid, 7, "Description *:", descriptionField);

        Button logButton = new Button("Log Fault");
        Button updateButton = new Button("Update Ticket");
        Button deleteButton = new Button("Delete Ticket");
        Button clearButton = new Button("Clear");

        logButton.setStyle("-fx-background-color: #2563eb; -fx-text-fill: white; -fx-font-weight: bold; -fx-background-radius: 7; -fx-padding: 8 12;");
        updateButton.setStyle("-fx-background-color: #0f172a; -fx-text-fill: white; -fx-font-weight: bold; -fx-background-radius: 7; -fx-padding: 8 12;");
        deleteButton.setStyle("-fx-background-color: #fee2e2; -fx-text-fill: #b91c1c; -fx-font-weight: bold; -fx-background-radius: 7; -fx-padding: 8 12;");
        clearButton.setStyle("-fx-background-color: #e2e8f0; -fx-text-fill: #1e293b; -fx-font-weight: bold; -fx-background-radius: 7; -fx-padding: 8 12;");

        for (Button btn : new Button[]{logButton, updateButton, deleteButton, clearButton}) {
            btn.setMaxWidth(Double.MAX_VALUE);
            HBox.setHgrow(btn, Priority.ALWAYS);
        }

        logButton.setOnAction(e -> handleLogFault());
        updateButton.setOnAction(e -> handleUpdateTicket());
        deleteButton.setOnAction(e -> handleDeleteTicket());
        clearButton.setOnAction(e -> {
            clearForm();
            faultTable.getSelectionModel().clearSelection();
            updateStatusBar("Form cleared.");
        });

        HBox row1 = new HBox(8, logButton, updateButton);
        HBox row2 = new HBox(8, deleteButton, clearButton);

        VBox card = new VBox(4, formTitle, formSub, grid, row1, row2);
        card.setPrefWidth(390);
        card.setPadding(new Insets(16));
        card.setStyle(
                "-fx-background-color: #ffffff;" +
                        "-fx-background-radius: 12;" +
                        "-fx-border-color: #cbd5e1;" +
                        "-fx-border-radius: 12;"
        );

        VBox wrapper = new VBox(card);
        wrapper.setPadding(new Insets(0, 14, 0, 0));
        return wrapper;
    }

    private void addRow(GridPane grid, int row, String label, Control control) {
        Label lbl = new Label(label);
        lbl.setStyle("-fx-text-fill: #334155; -fx-font-weight: bold;");
        grid.add(lbl, 0, row);
        grid.add(control, 1, row);
    }

    private TextField createInputField(String prompt) {
        TextField tf = new TextField();
        tf.setPromptText(prompt);
        tf.setStyle("-fx-background-radius: 6; -fx-border-color: #cbd5e1; -fx-border-radius: 6; -fx-padding: 6 8;");
        return tf;
    }

    private VBox buildCenterTableSection() {
        searchField = createInputField("Search ID, location, or description...");
        searchField.setPrefWidth(220);

        filterStatusCombo = new ComboBox<>(FXCollections.observableArrayList(
                "All", "Open", "In Progress", "Resolved"
        ));
        filterStatusCombo.getSelectionModel().selectFirst();

        filterCategoryCombo = new ComboBox<>(FXCollections.observableArrayList(
                "All", "Electrical & Lighting", "Plumbing & HVAC", "Classroom & AV",
                "Network & IT", "Furniture & Structural", "Safety & Security"
        ));
        filterCategoryCombo.getSelectionModel().selectFirst();

        openEmergencyOnlyCheck = new CheckBox("Open / Emergency Only");
        openEmergencyOnlyCheck.setStyle("-fx-text-fill: #334155; -fx-font-weight: bold;");

        HBox filterBar = new HBox(10,
                new Label("Search:"), searchField,
                new Label("Status:"), filterStatusCombo,
                new Label("Category:"), filterCategoryCombo,
                openEmergencyOnlyCheck
        );
        filterBar.setAlignment(Pos.CENTER_LEFT);
        filterBar.setPadding(new Insets(0, 0, 12, 0));

        faultTable = new TableView<>(filteredViewItems);
        faultTable.setColumnResizePolicy(TableView.CONSTRAINED_RESIZE_POLICY);
        faultTable.setPlaceholder(new Label("No matching fault tickets."));

        TableColumn<FaultTicket, String> idCol = new TableColumn<>("Ticket ID");
        idCol.setCellValueFactory(new PropertyValueFactory<>("id"));
        idCol.setMaxWidth(110);

        TableColumn<FaultTicket, String> locationCol = new TableColumn<>("Location");
        locationCol.setCellValueFactory(new PropertyValueFactory<>("location"));

        TableColumn<FaultTicket, String> categoryCol = new TableColumn<>("Category");
        categoryCol.setCellValueFactory(new PropertyValueFactory<>("category"));

        TableColumn<FaultTicket, String> typeCol = new TableColumn<>("Type");
        typeCol.setCellValueFactory(new PropertyValueFactory<>("faultCategoryType"));
        typeCol.setMaxWidth(110);
        typeCol.setCellFactory(col -> new TableCell<>() {
            @Override
            protected void updateItem(String type, boolean empty) {
                super.updateItem(type, empty);
                if (empty || type == null) {
                    setText(null);
                    setStyle("");
                } else {
                    setText(type);
                    if ("Emergency".equalsIgnoreCase(type)) {
                        setStyle("-fx-text-fill: #dc2626; -fx-font-weight: bold;");
                    } else {
                        setStyle("-fx-text-fill: #334155;");
                    }
                }
            }
        });

        TableColumn<FaultTicket, Integer> priorityCol = new TableColumn<>("Priority");
        priorityCol.setCellValueFactory(new PropertyValueFactory<>("priority"));
        priorityCol.setMaxWidth(85);

        TableColumn<FaultTicket, String> statusCol = new TableColumn<>("Status");
        statusCol.setCellValueFactory(new PropertyValueFactory<>("status"));
        statusCol.setMaxWidth(120);
        statusCol.setCellFactory(col -> new TableCell<>() {
            @Override
            protected void updateItem(String status, boolean empty) {
                super.updateItem(status, empty);
                if (empty || status == null) {
                    setText(null);
                    setStyle("");
                } else {
                    setText(status);
                    switch (status) {
                        case "Resolved" -> setStyle("-fx-text-fill: #15803d; -fx-font-weight: bold;");
                        case "In Progress" -> setStyle("-fx-text-fill: #b45309; -fx-font-weight: bold;");
                        default -> setStyle("-fx-text-fill: #b91c1c; -fx-font-weight: bold;");
                    }
                }
            }
        });

        TableColumn<FaultTicket, String> handlingCol = new TableColumn<>("Handling / SLA");
        handlingCol.setCellValueFactory(new PropertyValueFactory<>("handlingSummary"));

        TableColumn<FaultTicket, String> descCol = new TableColumn<>("Description");
        descCol.setCellValueFactory(new PropertyValueFactory<>("description"));

        faultTable.getColumns().addAll(
                idCol, locationCol, categoryCol, typeCol, priorityCol, statusCol, handlingCol, descCol
        );

        VBox centerCard = new VBox(filterBar, faultTable);
        centerCard.setPadding(new Insets(16));
        centerCard.setStyle(
                "-fx-background-color: #ffffff;" +
                        "-fx-background-radius: 12;" +
                        "-fx-border-color: #cbd5e1;" +
                        "-fx-border-radius: 12;"
        );
        VBox.setVgrow(faultTable, Priority.ALWAYS);
        return centerCard;
    }

    private HBox buildStatusBar() {
        statusBarLabel = new Label("Ready.");
        statusBarLabel.setStyle("-fx-text-fill: #475569; -fx-font-size: 12px;");

        HBox bar = new HBox(statusBarLabel);
        bar.setPadding(new Insets(10, 4, 0, 4));
        bar.setAlignment(Pos.CENTER_LEFT);
        return bar;
    }

    private void wireListenersAndFilters() {
        faultTypeCombo.valueProperty().addListener((obs, oldVal, newVal) -> updateHandlingPrompt(newVal));
        updateHandlingPrompt(faultTypeCombo.getValue());

        searchField.textProperty().addListener((obs, oldVal, newVal) ->
                refreshTableAndSummary("Filtered by search: \"" + newVal.trim() + "\""));
        filterStatusCombo.valueProperty().addListener((obs, oldVal, newVal) ->
                refreshTableAndSummary("Filtered by status: " + newVal));
        filterCategoryCombo.valueProperty().addListener((obs, oldVal, newVal) ->
                refreshTableAndSummary("Filtered by category: " + newVal));
        openEmergencyOnlyCheck.selectedProperty().addListener((obs, oldVal, newVal) ->
                refreshTableAndSummary(newVal ? "Showing Open / Emergency faults only." : "Showing all statuses & types."));

        maintenanceService.getTickets().addListener((ListChangeListener<FaultTicket>) change ->
                refreshTableAndSummary(null));

        faultTable.getSelectionModel().selectedItemProperty().addListener((obs, oldSelection, selected) -> {
            if (selected != null) {
                populateFormFromTicket(selected);
            }
        });
    }

    private void updateHandlingPrompt(String faultType) {
        if ("Emergency".equalsIgnoreCase(faultType)) {
            handlingLabel.setText("Response SLA (hrs) *:");
            handlingField.setPromptText("Positive hours (e.g., 2)");
        } else {
            handlingLabel.setText("Assigned Technician:");
            handlingField.setPromptText("Technician name (or leave blank)");
        }
    }

    private void populateFormFromTicket(FaultTicket ticket) {
        idField.setText(ticket.getId());
        idField.setDisable(true);
        locationField.setText(ticket.getLocation());
        categoryCombo.setValue(ticket.getCategory());
        faultTypeCombo.setValue(ticket.getFaultCategoryType());
        priorityField.setText(String.valueOf(ticket.getPriority()));
        statusCombo.setValue(ticket.getStatus());
        descriptionField.setText(ticket.getDescription());

        if (ticket instanceof EmergencyFault emergency) {
            handlingField.setText(String.valueOf(emergency.getResponseTargetHours()));
        } else if (ticket instanceof StandardFault standard) {
            handlingField.setText(standard.getAssignedTechnician());
        } else {
            handlingField.setText("");
        }
    }

    private void handleLogFault() {
        String rawId = idField.getText().trim();
        String rawLocation = locationField.getText().trim();
        String rawDescription = descriptionField.getText().trim();

        if (rawId.isEmpty() || rawLocation.isEmpty() || rawDescription.isEmpty()) {
            showAlert(Alert.AlertType.WARNING, "Missing Required Fields",
                    "Please enter Ticket ID, Location, and Description before logging a fault.");
            return;
        }

        boolean duplicateId = maintenanceService.getTickets().stream()
                .anyMatch(t -> t.getId().equalsIgnoreCase(rawId));
        if (duplicateId) {
            showAlert(Alert.AlertType.WARNING, "Duplicate Ticket ID",
                    "A fault ticket with ID '" + rawId + "' already exists. Please use a unique ID.");
            return;
        }

        try {
            int priority = MaintenanceService.parsePositiveInt(priorityField.getText(), "Priority");
            FaultTicket ticket = maintenanceService.createFaultObject(
                    rawId,
                    rawLocation,
                    categoryCombo.getValue(),
                    faultTypeCombo.getValue(),
                    priority,
                    statusCombo.getValue(),
                    rawDescription,
                    handlingField.getText()
            );
            maintenanceService.addFault(ticket);
            clearForm();
            refreshTableAndSummary("Logged new fault ticket: " + ticket.getId());
        } catch (IllegalArgumentException ex) {
            showAlert(Alert.AlertType.ERROR, "Invalid Input", ex.getMessage());
        }
    }

    private void handleUpdateTicket() {
        FaultTicket selected = faultTable.getSelectionModel().getSelectedItem();
        if (selected == null) {
            showAlert(Alert.AlertType.WARNING, "No Ticket Selected",
                    "Please select a fault row from the table first to update it.");
            return;
        }

        String rawLocation = locationField.getText().trim();
        String rawDescription = descriptionField.getText().trim();
        if (rawLocation.isEmpty() || rawDescription.isEmpty()) {
            showAlert(Alert.AlertType.WARNING, "Missing Required Fields",
                    "Location and Description cannot be empty.");
            return;
        }

        try {
            int priority = MaintenanceService.parsePositiveInt(priorityField.getText(), "Priority");
            maintenanceService.updateFault(
                    selected,
                    rawLocation,
                    categoryCombo.getValue(),
                    faultTypeCombo.getValue(),
                    priority,
                    statusCombo.getValue(),
                    rawDescription,
                    handlingField.getText()
            );
            clearForm();
            faultTable.getSelectionModel().clearSelection();
            refreshTableAndSummary("Updated ticket: " + selected.getId());
        } catch (IllegalArgumentException ex) {
            showAlert(Alert.AlertType.ERROR, "Invalid Input", ex.getMessage());
        }
    }

    private void handleDeleteTicket() {
        FaultTicket selected = faultTable.getSelectionModel().getSelectedItem();
        if (selected == null) {
            showAlert(Alert.AlertType.WARNING, "No Ticket Selected",
                    "Please select a fault row from the table first to delete it.");
            return;
        }

        Alert confirmAlert = new Alert(Alert.AlertType.CONFIRMATION);
        confirmAlert.setTitle("Confirm Delete");
        confirmAlert.setHeaderText("Delete Fault Ticket " + selected.getId() + "?");
        confirmAlert.setContentText("Are you sure you want to permanently remove this fault record?");

        Optional<ButtonType> result = confirmAlert.showAndWait();
        if (result.isPresent() && result.get() == ButtonType.OK) {
            String deletedId = selected.getId();
            maintenanceService.deleteFault(selected);
            clearForm();
            faultTable.getSelectionModel().clearSelection();
            refreshTableAndSummary("Deleted ticket: " + deletedId);
        } else {
            updateStatusBar("Delete cancelled for ticket " + selected.getId() + ".");
        }
    }

    private void clearForm() {
        idField.clear();
        idField.setDisable(false);
        locationField.clear();
        categoryCombo.getSelectionModel().selectFirst();
        faultTypeCombo.getSelectionModel().selectFirst();
        priorityField.clear();
        handlingField.clear();
        statusCombo.getSelectionModel().selectFirst();
        descriptionField.clear();
    }

    private void refreshTableAndSummary(String message) {
        filteredViewItems.setAll(maintenanceService.filterFaults(
                searchField.getText(),
                filterStatusCombo.getValue(),
                filterCategoryCombo.getValue(),
                openEmergencyOnlyCheck.isSelected()
        ));

        totalCountLabel.setText(String.valueOf(maintenanceService.getTotalCount()));
        openCountLabel.setText(String.valueOf(maintenanceService.getOpenCount()));
        resolvedCountLabel.setText(String.valueOf(maintenanceService.getResolvedCount()));

        if (message != null && !message.isBlank()) {
            updateStatusBar(message);
        }
    }

    private void updateStatusBar(String message) {
        if (statusBarLabel != null) {
            statusBarLabel.setText(message);
        }
    }

    private void showAlert(Alert.AlertType type, String title, String content) {
        Alert alert = new Alert(type);
        alert.setTitle(title);
        alert.setHeaderText(null);
        alert.setContentText(content);
        alert.showAndWait();
    }

    private void seedSampleData() {
        maintenanceService.addFault(new StandardFault(
                "FLT-101", "Lecture Hall A-102", "Classroom & AV", 2,
                "Open", "Ceiling projector lamp flickers and loses HDMI signal", "Dawit Bekele"
        ));
        maintenanceService.addFault(new EmergencyFault(
                "FLT-102", "Chemistry Lab 3", "Plumbing & HVAC", 1,
                "In Progress", "Active water leak near eyewash station and floor drain", 2
        ));
        maintenanceService.addFault(new StandardFault(
                "FLT-103", "Dormitory Block C - 2nd Floor", "Electrical & Lighting", 3,
                "Resolved", "Replaced two burnt corridor LED tube fixtures", "Hanna Tadesse"
        ));
    }
}