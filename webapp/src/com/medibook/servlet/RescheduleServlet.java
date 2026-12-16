package com.medibook.servlet;

import com.google.gson.*;
import com.medibook.util.ConfigLoader;
import com.medibook.util.HttpClientHelper;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.*;
import java.io.IOException;
import java.net.http.HttpResponse;

@WebServlet("/reschedule")
public class RescheduleServlet extends HttpServlet {
    @Override protected void doGet(HttpServletRequest req, HttpServletResponse resp) throws ServletException, IOException {
        try {
            int id = Integer.parseInt(req.getParameter("appointment_id"));
            HttpResponse<String> appointment = HttpClientHelper.sendGet(ConfigLoader.getAppointmentServiceUrl() + "/api/appointments/" + id);
            if (appointment.statusCode() != 200) { HttpClientHelper.handleApiError(req, resp, appointment, "Unable to load appointment"); return; }
            JsonObject data = JsonParser.parseString(appointment.body()).getAsJsonObject();
            HttpResponse<String> slots = HttpClientHelper.sendGet(ConfigLoader.getDoctorServiceUrl() + "/api/doctors/" + data.get("doctor_id").getAsInt() + "/slots");
            if (slots.statusCode() != 200) { HttpClientHelper.handleApiError(req, resp, slots, "Unable to load available slots"); return; }
            req.setAttribute("appointment", data); req.setAttribute("slots", JsonParser.parseString(slots.body()).getAsJsonArray());
            req.getRequestDispatcher("reschedule.jsp").forward(req, resp);
        } catch (NumberFormatException e) { HttpClientHelper.forwardError(req, resp, 400, "Invalid appointment ID"); }
        catch (Exception e) { HttpClientHelper.forwardError(req, resp, 503, "This service is temporarily unavailable"); }
    }
    @Override protected void doPost(HttpServletRequest req, HttpServletResponse resp) throws ServletException, IOException {
        try {
            int id = Integer.parseInt(req.getParameter("appointment_id")), slot = Integer.parseInt(req.getParameter("new_slot_id"));
            JsonObject body = new JsonObject(); body.addProperty("new_slot_id", slot);
            HttpResponse<String> api = HttpClientHelper.sendPut(ConfigLoader.getAppointmentServiceUrl() + "/api/appointments/" + id + "/reschedule", body.toString());
            if (api.statusCode() != 200) { HttpClientHelper.handleApiError(req, resp, api, "Unable to reschedule appointment"); return; }
            resp.sendRedirect("myappointments?rescheduled=true");
        } catch (NumberFormatException e) { HttpClientHelper.forwardError(req, resp, 400, "Choose a valid available slot"); }
        catch (Exception e) { HttpClientHelper.forwardError(req, resp, 503, "This service is temporarily unavailable"); }
    }
}
