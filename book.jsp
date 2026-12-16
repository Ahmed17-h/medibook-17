<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ page import="com.google.gson.JsonObject, com.medibook.util.ConfigLoader, com.medibook.util.HttpClientHelper" %>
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
    JsonObject doctor = (JsonObject) request.getAttribute("doctor");
    JsonObject slot = (JsonObject) request.getAttribute("slot");
    JsonObject quote = (JsonObject) request.getAttribute("quote");
    if (doctor == null || slot == null || quote == null) {
        response.sendRedirect("index");
        return;
    }
    int doctorId = doctor.get("doctor_id").getAsInt();
    int slotId = slot.get("slot_id").getAsInt();
    double loyaltyDiscount = quote.get("loyalty_discount").getAsDouble();
    double insuranceCovered = quote.get("insurance_covered").getAsDouble();
    String insurancePlan = quote.get("insurance_plan").isJsonNull() ? null : quote.get("insurance_plan").getAsString();
%>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title><%= ConfigLoader.getClinicName() %> - Confirm Booking</title>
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
    <h2 class="page-title">Confirm Your Appointment</h2>
    <p class="subtitle">Check the details and the price below, then confirm your booking.</p>

    <section class="card">
        <h3 class="card-title">Appointment details</h3>
        <dl class="details">
            <dt>Doctor</dt>
            <dd><%= HttpClientHelper.escapeHtml(doctor.get("name").getAsString()) %></dd>
            <dt>Specialty</dt>
            <dd><%= HttpClientHelper.escapeHtml(doctor.get("specialty").getAsString()) %></dd>
            <dt>Room</dt>
            <dd><%= HttpClientHelper.escapeHtml(doctor.get("room").getAsString()) %></dd>
            <dt>Date</dt>
            <dd><%= HttpClientHelper.escapeHtml(slot.get("slot_date").getAsString()) %></dd>
            <dt>Time</dt>
            <dd><%= HttpClientHelper.escapeHtml(slot.get("start_time").getAsString()) %></dd>
        </dl>
    </section>

    <section class="card">
        <h3 class="card-title">Price breakdown</h3>
        <div class="table-wrap">
            <table class="price-table">
                <tbody>
                    <tr>
                        <td>Consultation fee</td>
                        <td class="amount"><%= egp(quote.get("consultation_fee").getAsDouble()) %></td>
                    </tr>
                    <tr>
                        <td>Loyalty discount</td>
                        <td class="amount"><%= loyaltyDiscount > 0 ? "-" + egp(loyaltyDiscount) : egp(0) %></td>
                    </tr>
                    <tr>
                        <td>Insurance coverage <%= insurancePlan != null ? "(" + HttpClientHelper.escapeHtml(insurancePlan) + ")" : "(no insurance)" %></td>
                        <td class="amount"><%= insuranceCovered > 0 ? "-" + egp(insuranceCovered) : egp(0) %></td>
                    </tr>
                    <tr>
                        <td>Booking fee</td>
                        <td class="amount"><%= egp(quote.get("booking_fee").getAsDouble()) %></td>
                    </tr>
                    <tr class="total-row">
                        <td>Total to pay</td>
                        <td class="amount"><%= egp(quote.get("total").getAsDouble()) %></td>
                    </tr>
                </tbody>
            </table>
        </div>
    </section>

    <section class="card">
        <form action="book" method="post">
            <input type="hidden" name="doctor_id" value="<%= doctorId %>">
            <input type="hidden" name="slot_id" value="<%= slotId %>">
            <div class="form-group">
                <label for="reason">Reason for the visit:</label>
                <textarea id="reason" name="reason" rows="3" maxlength="255" placeholder="e.g. Check-up, chest pain, skin rash"></textarea>
            </div>
            <div class="btn-row">
                <button type="submit" class="btn">Confirm Booking</button>
                <a href="slots?doctor_id=<%= doctorId %>" class="btn btn-light">Back to Slots</a>
            </div>
        </form>
    </section>
</main>
</body>
</html>
