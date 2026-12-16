<%@ page contentType="text/html;charset=UTF-8" language="java" %>
    <%@ page
        import="com.google.gson.JsonArray, com.google.gson.JsonObject, com.medibook.util.ConfigLoader, com.medibook.util.HttpClientHelper"
        %>
        <%@ page import="java.util.ArrayList, java.util.LinkedHashMap, java.util.List, java.util.Map" %>
            <% if (session==null || session.getAttribute("patient_id")==null) { response.sendRedirect("login.jsp");
                return; } JsonObject doctor=(JsonObject) request.getAttribute("doctor"); if (doctor==null) {
                response.sendRedirect("index"); return; } JsonArray slots=(JsonArray) request.getAttribute("slots");
                Map<String, List<JsonObject>> groupedSlots = new LinkedHashMap<>();
                    if (slots != null) {
                    for (int i = 0; i < slots.size(); i++) { JsonObject slot=slots.get(i).getAsJsonObject(); String
                        slotDate=slot.get("slot_date").getAsString(); groupedSlots.computeIfAbsent(slotDate, k -> new
                        ArrayList<>()).add(slot);
                            }
                            }
                            %>
                            <!DOCTYPE html>
                            <html lang="en">

                            <head>
                                <meta charset="UTF-8">
                                <meta name="viewport" content="width=device-width, initial-scale=1">
                                <title>
                                    <%= ConfigLoader.getClinicName() %> - Available Slots
                                </title>
                                <link rel="stylesheet" href="<%= request.getContextPath() %>/css/style.css">
                            </head>

                            <body>
                                <header class="topbar">
                                    <div class="topbar-inner">
                                        <a class="brand" href="index">
                                            <%= ConfigLoader.getClinicName() %>
                                        </a>
                                        <nav class="topnav">
                                            <a href="logout">Logout</a>
                                        </nav>
                                    </div>
                                </header>

                                <main class="container">
                                    <h2 class="page-title">Available Slots for <%=
                                            HttpClientHelper.escapeHtml(doctor.get("name").getAsString()) %> (<%=
                                                HttpClientHelper.escapeHtml(doctor.get("specialty").getAsString()) %>)
                                    </h2>
                                    <p class="info-bar">
                                        <span>Room: <strong>
                                                <%= HttpClientHelper.escapeHtml(doctor.get("room").getAsString()) %>
                                            </strong></span>
                                        <span>Fee: <strong>
                                                <%= String.format(java.util.Locale.US, "%.2f EGP" ,
                                                    doctor.get("consultation_fee").getAsDouble()) %>
                                            </strong></span>
                                    </p>

                                    <% if (!groupedSlots.isEmpty()) { for (Map.Entry<String, List<JsonObject>> entry :
                                        groupedSlots.entrySet()) { %>
                                        <section>
                                            <h3>Date: <%= HttpClientHelper.escapeHtml(entry.getKey()) %>
                                            </h3>
                                            <div class="table-wrap">
                                                <table>
                                                    <thead>
                                                        <tr>
                                                            <th>Slot ID</th>
                                                            <th>Time</th>
                                                            <th>Status</th>
                                                            <th>Action</th>
                                                        </tr>
                                                    </thead>
                                                    <tbody>
                                                        <% for (JsonObject slot : entry.getValue()) { %>
                                                            <tr>
                                                                <td>
                                                                    <%= slot.get("slot_id").getAsInt() %>
                                                                </td>
                                                                <td>
                                                                    <%= HttpClientHelper.escapeHtml(slot.get("start_time").getAsString())
                                                                        %>
                                                                </td>
                                                                <td><span class="badge">
                                                                        <%= HttpClientHelper.escapeHtml(slot.get("status").getAsString())
                                                                            %>
                                                                    </span></td>
                                                                <td><a class="btn btn-sm" href="quote?doctor_id=<%= doctor.get("doctor_id").getAsInt() %>&amp;slot_id=<%= slot.get("slot_id").getAsInt() %>">Book</a>
                                                                </td>
                                                            </tr>
                                                            <% } %>
                                                    </tbody>
                                                </table>
                                            </div>
                                        </section>
                                        <% } } else { %>
                                            <p class="alert alert-error">No available slots for this doctor.</p>
                                            <% } %>

                                                <div class="actions">
                                                    <a href="index" class="btn btn-light">Back to Doctors</a>
                                                </div>
                                </main>
                            </body>

                            </html>