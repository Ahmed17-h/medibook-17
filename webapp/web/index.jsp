<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ page import="com.google.gson.JsonArray, com.google.gson.JsonObject, com.medibook.util.ConfigLoader, com.medibook.util.HttpClientHelper" %>
<%
    if (session == null || session.getAttribute("patient_id") == null) {
        response.sendRedirect("login.jsp");
        return;
    }
    if (request.getAttribute("doctors") == null) {
        request.getRequestDispatcher("index").forward(request, response);
        return;
    }
    String patientName = String.valueOf(session.getAttribute("patient_name"));
    String currentSpecialty = request.getAttribute("specialty") != null ? (String) request.getAttribute("specialty") : "";
%>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title><%= ConfigLoader.getClinicName() %> - Doctors</title>
    <link rel="stylesheet" href="<%= request.getContextPath() %>/css/style.css">
</head>
<body>
<header class="topbar">
    <div class="topbar-inner">
        <a class="brand" href="index"><%= ConfigLoader.getClinicName() %></a>
        <nav class="topnav">
            <a href="myappointments">My Appointments</a>
            <a href="doctor-dashboard">Doctor Dashboard</a>
            <a href="logout">Logout</a>
        </nav>
    </div>
</header>

<main class="container">
    <h2 class="page-title">Welcome to <%= ConfigLoader.getClinicName() %>, <%= HttpClientHelper.escapeHtml(patientName) %>!</h2>
    <p class="subtitle">Choose a doctor to see the available time slots.</p>

    <section>
        <h3>Available Doctors</h3>

        <form action="index" method="get" class="filter-form">
            <div class="form-group">
                <label for="specialty">Filter by Specialty:</label>
                <input type="text" id="specialty" name="specialty" value="<%= HttpClientHelper.escapeHtml(currentSpecialty) %>" placeholder="e.g. ENT, Cardiology">
            </div>
            <button type="submit" class="btn">Filter</button>
            <a href="index" class="btn btn-light">Clear</a>
        </form>

        <div class="table-wrap">
            <table>
                <thead>
                    <tr>
                        <th>Doctor Name</th>
                        <th>Specialty</th>
                        <th>Consultation Fee</th>
                        <th>Room</th>
                        <th>Action</th>
                    </tr>
                </thead>
                <tbody>
                    <%
                        JsonArray doctors = (JsonArray) request.getAttribute("doctors");
                        if (doctors != null && doctors.size() > 0) {
                            for (int i = 0; i < doctors.size(); i++) {
                                JsonObject doc = doctors.get(i).getAsJsonObject();
                    %>
                    <tr>
                        <td><%= HttpClientHelper.escapeHtml(doc.get("name").getAsString()) %></td>
                        <td><%= HttpClientHelper.escapeHtml(doc.get("specialty").getAsString()) %></td>
                        <td><%= String.format(java.util.Locale.US, "%.2f EGP", doc.get("consultation_fee").getAsDouble()) %></td>
                        <td><%= HttpClientHelper.escapeHtml(doc.get("room").getAsString()) %></td>
                        <td><a class="btn btn-sm" href="slots?doctor_id=<%= doc.get("doctor_id").getAsInt() %>">View Slots</a></td>
                    </tr>
                    <%
                            }
                        } else {
                    %>
                    <tr><td colspan="5" class="empty">No doctors found.</td></tr>
                    <% } %>
                </tbody>
            </table>
        </div>
    </section>
</main>
</body>
</html>
