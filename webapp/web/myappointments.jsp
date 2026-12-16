<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ page import="com.google.gson.*, com.medibook.util.ConfigLoader, com.medibook.util.HttpClientHelper" %>
<%
    if (session == null || session.getAttribute("patient_id") == null) { response.sendRedirect("login.jsp"); return; }
    JsonObject patient = (JsonObject) request.getAttribute("patient");
    JsonArray appointments = (JsonArray) request.getAttribute("appointments");
    if (patient == null || appointments == null) { response.sendRedirect("myappointments"); return; }
%>
<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title><%= ConfigLoader.getClinicName() %> - My Appointments</title><link rel="stylesheet" href="<%= request.getContextPath() %>/css/style.css"></head><body>
<header class="topbar"><div class="topbar-inner"><a class="brand" href="index"><%= ConfigLoader.getClinicName() %></a><nav class="topnav"><a href="index">Doctors</a><a href="doctor-dashboard">Doctor Dashboard</a><a href="logout">Logout</a></nav></div></header>
<main class="container"><h2 class="page-title">My Appointments</h2>
<p class="info-bar"><span>Patient: <strong><%= HttpClientHelper.escapeHtml(patient.get("name").getAsString()) %></strong></span><span>Email: <strong><%= HttpClientHelper.escapeHtml(patient.get("email").getAsString()) %></strong></span><span>Completed visits: <strong><%= patient.get("completed_visits").getAsInt() %></strong></span></p>
<% if (request.getParameter("cancelled") != null) { %><p class="alert alert-success">Appointment cancelled.</p><% } %>
<% if (request.getParameter("rescheduled") != null) { %><p class="alert alert-success">Appointment rescheduled.</p><% } %>
<div class="table-wrap"><table><thead><tr><th>Appointment</th><th>Doctor</th><th>Date and time</th><th>Reason</th><th>Status</th><th>Actions</th></tr></thead><tbody>
<% if (appointments.size() == 0) { %><tr><td colspan="6" class="empty">No appointments yet.</td></tr><%
   } else {
       for (JsonElement element : appointments) {
           JsonObject a = element.getAsJsonObject();
           String status = a.get("status").getAsString();

           // Doctor name from the Doctor & Schedule Service; the id is only a fallback.
           String doctorLabel = "Doctor #" + a.get("doctor_id").getAsInt();
           if (a.has("doctor") && a.get("doctor").isJsonObject()) {
               JsonObject doctor = a.getAsJsonObject("doctor");
               if (doctor.has("name") && !doctor.get("name").isJsonNull() && !doctor.get("name").getAsString().trim().isEmpty()) {
                   doctorLabel = doctor.get("name").getAsString();
                   if (doctor.has("specialty") && !doctor.get("specialty").isJsonNull()) {
                       doctorLabel = doctorLabel + " (" + doctor.get("specialty").getAsString() + ")";
                   }
               }
           }

           // Real appointment date and start time from the slot the appointment holds.
           String slotLabel = "Slot #" + a.get("slot_id").getAsInt();
           if (a.has("slot") && a.get("slot").isJsonObject()) {
               JsonObject slot = a.getAsJsonObject("slot");
               if (slot.has("slot_date") && !slot.get("slot_date").isJsonNull()
                       && slot.has("start_time") && !slot.get("start_time").isJsonNull()) {
                   slotLabel = slot.get("slot_date").getAsString() + " at " + slot.get("start_time").getAsString();
               }
           }
%>
<tr>
<td>#<%= a.get("appointment_id").getAsInt() %></td>
<td><%= HttpClientHelper.escapeHtml(doctorLabel) %></td>
<td><%= HttpClientHelper.escapeHtml(slotLabel) %></td>
<td><%= HttpClientHelper.escapeHtml(a.get("reason").isJsonNull() ? "" : a.get("reason").getAsString()) %></td>
<td><span class="badge"><%= HttpClientHelper.escapeHtml(status) %></span></td>
<td>
<% if ("CONFIRMED".equals(status)) { %><div class="btn-row"><form action="cancel" method="post"><input type="hidden" name="appointment_id" value="<%= a.get("appointment_id").getAsInt() %>"><button class="btn btn-sm" type="submit">Cancel</button></form><a class="btn btn-sm btn-light" href="reschedule?appointment_id=<%= a.get("appointment_id").getAsInt() %>">Reschedule</a></div><% } else { %><span class="muted"><%= HttpClientHelper.escapeHtml(status) %></span><% } %>
</td>
</tr>
<%     }
   } %></tbody></table></div><div class="actions"><a href="index" class="btn">Book an appointment</a></div></main></body></html>
