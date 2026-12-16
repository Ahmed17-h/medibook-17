package com.medibook.servlet;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.medibook.util.ConfigLoader;
import com.medibook.util.HttpClientHelper;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.*;
import java.io.IOException;
import java.net.http.HttpResponse;

/**
 * Loads the patient's appointments and enriches every row with the doctor's name and the
 * slot's date and time, so the page can show "Dr. Mona Khaled" and "2026-12-27 at 10:00"
 * instead of "Doctor #1" and "Slot #5". The data comes from the Doctor & Schedule
 * Service, which already owns it; nothing is hardcoded here.
 */
@WebServlet("/myappointments")
public class MyAppointmentsServlet extends HttpServlet {
    @Override protected void doGet(HttpServletRequest req, HttpServletResponse resp) throws ServletException, IOException {
        HttpSession session = req.getSession(false);
        if (session == null || session.getAttribute("patient_id") == null) { resp.sendRedirect("login.jsp"); return; }
        int id = ((Number) session.getAttribute("patient_id")).intValue();
        try {
            HttpResponse<String> api = HttpClientHelper.sendGet(ConfigLoader.getPatientServiceUrl() + "/api/patients/" + id + "/appointments");
            if (api.statusCode() != 200) { HttpClientHelper.handleApiError(req, resp, api, "Unable to load appointments"); return; }
            JsonObject data = JsonParser.parseString(api.body()).getAsJsonObject();
            JsonArray appointments = new JsonArray();
            for (JsonElement element : data.getAsJsonArray("appointments")) {
                JsonObject appointment = element.getAsJsonObject().deepCopy();
                addDoctorDetails(appointment);
                addSlotDetails(appointment);
                appointments.add(appointment);
            }
            req.setAttribute("patient", data.getAsJsonObject("patient"));
            req.setAttribute("appointments", appointments);
            req.getRequestDispatcher("myappointments.jsp").forward(req, resp);
        } catch (Exception e) { HttpClientHelper.forwardError(req, resp, 503, "This service is temporarily unavailable"); }
    }

    /**
     * Adds appointment.doctor = {doctor_id, name, specialty, room} when the Doctor Service answers.
     * When it does not, the row keeps its doctor_id and the page falls back to "Doctor #id".
     */
    private void addDoctorDetails(JsonObject appointment) {
        if (!appointment.has("doctor_id") || appointment.get("doctor_id").isJsonNull()) { return; }
        int doctorId = appointment.get("doctor_id").getAsInt();
        try {
            HttpResponse<String> api = HttpClientHelper.sendGet(ConfigLoader.getDoctorServiceUrl() + "/api/doctors/" + doctorId);
            if (api.statusCode() != 200) { return; }
            JsonObject doctor = JsonParser.parseString(api.body()).getAsJsonObject();
            JsonObject summary = new JsonObject();
            summary.addProperty("doctor_id", doctorId);
            copyString(doctor, summary, "name");
            copyString(doctor, summary, "specialty");
            copyString(doctor, summary, "room");
            appointment.add("doctor", summary);
        } catch (Exception ignored) {
            // Page falls back to the doctor id; a failed lookup must not fail the whole page.
        }
    }

    /**
     * Adds appointment.slot = {slot_id, slot_date, start_time} when the Doctor Service answers.
     */
    private void addSlotDetails(JsonObject appointment) {
        if (!appointment.has("slot_id") || appointment.get("slot_id").isJsonNull()) { return; }
        int slotId = appointment.get("slot_id").getAsInt();
        try {
            HttpResponse<String> api = HttpClientHelper.sendGet(ConfigLoader.getDoctorServiceUrl() + "/api/slots/" + slotId);
            if (api.statusCode() != 200) { return; }
            JsonObject slot = JsonParser.parseString(api.body()).getAsJsonObject();
            JsonObject summary = new JsonObject();
            summary.addProperty("slot_id", slotId);
            copyString(slot, summary, "slot_date");
            copyString(slot, summary, "start_time");
            appointment.add("slot", summary);
        } catch (Exception ignored) {
            // Page falls back to the slot id.
        }
    }

    private void copyString(JsonObject source, JsonObject target, String field) {
        if (source.has(field) && !source.get(field).isJsonNull()) {
            target.addProperty(field, source.get(field).getAsString());
        }
    }
}
