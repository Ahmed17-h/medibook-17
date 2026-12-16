<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ page import="com.google.gson.JsonObject, com.google.gson.JsonParser, com.medibook.util.ConfigLoader, com.medibook.util.HttpClientHelper" %>
<%!
    private static String egp(double amount) {
        return String.format(java.util.Locale.US, "%.2f EGP", amount);
    }
%>
<%
    if (session == null || session.getAttribute("patient_id") == null) {
        response.sendRedirect("login.jsp");
        return;
    }
    Object stored = session.getAttribute("last_booking");
    if (stored == null) {
        response.sendRedirect("index");
        return;
    }
    JsonObject booking = JsonParser.parseString((String) stored).getAsJsonObject();
    JsonObject doctor = booking.getAsJsonObject("doctor");
    JsonObject slot = booking.getAsJsonObject("slot");
    JsonObject invoice = booking.getAsJsonObject("invoice");
    boolean notificationSent = "SENT".equals(booking.get("notification").getAsString());
%>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title><%= ConfigLoader.getClinicName() %> - Booking Confirmed</title>
    <link rel="stylesheet" href="<%= request.getContextPath() %>/css/style.css">
</head>
<body>
<header class="topbar">
    <div class="topbar-inner">
        <a class="brand" href="index"><%= ConfigLoader.getClinicName() %></a>
        <nav class="topnav">
            <a href="logout">Logout</a>
        </nav>
    </div>
</header>

<main class="container narrow-lg">
    <h2 class="page-title">Booking Confirmed</h2>
    <p class="alert alert-success">Your appointment is confirmed. Appointment number: <strong>#<%= booking.get("appointment_id").getAsInt() %></strong></p>

    <section class="card">
        <h3 class="card-title">Appointment details</h3>
        <dl class="details">
            <dt>Appointment number</dt>
            <dd>#<%= booking.get("appointment_id").getAsInt() %></dd>
            <dt>Status</dt>
            <dd><span class="badge"><%= HttpClientHelper.escapeHtml(booking.get("status").getAsString()) %></span></dd>
            <dt>Doctor</dt>
            <dd><%= HttpClientHelper.escapeHtml(doctor.get("name").getAsString()) %></dd>
            <dt>Room</dt>
            <dd><%= HttpClientHelper.escapeHtml(doctor.get("room").getAsString()) %></dd>
            <dt>Date</dt>
            <dd><%= HttpClientHelper.escapeHtml(slot.get("slot_date").getAsString()) %></dd>
            <dt>Time</dt>
            <dd><%= HttpClientHelper.escapeHtml(slot.get("start_time").getAsString()) %></dd>
        </dl>
    </section>

    <section class="card">
        <h3 class="card-title">Payment</h3>
        <div class="table-wrap">
            <table class="price-table">
                <tbody>
                    <tr>
                        <td>Covered by insurance</td>
                        <td class="amount"><%= egp(invoice.get("insurance_covered").getAsDouble()) %></td>
                    </tr>
                    <tr>
                        <td>Booking fee</td>
                        <td class="amount"><%= egp(invoice.get("booking_fee").getAsDouble()) %></td>
                    </tr>
                    <tr class="total-row">
                        <td>Total to pay</td>
                        <td class="amount"><%= egp(invoice.get("total").getAsDouble()) %></td>
                    </tr>
                </tbody>
            </table>
        </div>
    </section>

    <% if (notificationSent) { %>
        <p class="alert alert-success">Notification: <strong>SENT</strong>. A confirmation was sent by email and SMS.</p>
    <% } else { %>
        <p class="alert alert-warning">Notification: <strong>FAILED</strong>. Your appointment is confirmed, but the confirmation message could not be sent.</p>
    <% } %>

    <div class="actions">
        <a href="index" class="btn">Back to Doctors</a>
    </div>
</main>
</body>
</html>
