package com.medibook.servlet;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.medibook.util.ConfigLoader;
import com.medibook.util.HttpClientHelper;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;
import java.net.http.HttpResponse;

/**
 * Step 2 of booking: sends the booking to the Appointment Service, keeps the reply in the
 * session and redirects to confirmation.jsp (so refreshing the page never books twice).
 */
@WebServlet("/book")
public class BookServlet extends HttpServlet {
    private static final int MAX_REASON_LENGTH = 255;

    @Override
    protected void doGet(HttpServletRequest req, HttpServletResponse resp) throws ServletException, IOException {
        resp.sendRedirect("index");
    }

    @Override
    protected void doPost(HttpServletRequest req, HttpServletResponse resp) throws ServletException, IOException {
        req.setCharacterEncoding("UTF-8");
        HttpSession session = req.getSession(false);
        if (session == null || session.getAttribute("patient_id") == null) {
            resp.sendRedirect("login.jsp");
            return;
        }
        int patientId = ((Number) session.getAttribute("patient_id")).intValue();

        int doctorId;
        int slotId;
        try {
            doctorId = Integer.parseInt(req.getParameter("doctor_id").trim());
            slotId = Integer.parseInt(req.getParameter("slot_id").trim());
            if (doctorId <= 0 || slotId <= 0) {
                throw new NumberFormatException("ids must be positive");
            }
        } catch (NumberFormatException | NullPointerException e) {
            HttpClientHelper.forwardError(req, resp, HttpServletResponse.SC_BAD_REQUEST,
                    "Invalid doctor or slot. Please choose a slot again.");
            return;
        }

        String reason = req.getParameter("reason");
        reason = reason == null ? "" : reason.trim();
        if (reason.length() > MAX_REASON_LENGTH) {
            HttpClientHelper.forwardError(req, resp, HttpServletResponse.SC_BAD_REQUEST,
                    "The reason is too long (maximum " + MAX_REASON_LENGTH + " characters).");
            return;
        }

        try {
            JsonObject body = new JsonObject();
            body.addProperty("patient_id", patientId);
            body.addProperty("doctor_id", doctorId);
            body.addProperty("slot_id", slotId);
            body.addProperty("reason", reason);

            HttpResponse<String> response = HttpClientHelper.sendPost(
                    ConfigLoader.getAppointmentServiceUrl() + "/api/appointments/book", body.toString());
            if (response.statusCode() != 201) {
                HttpClientHelper.handleApiError(req, resp, response, "The booking could not be completed");
                return;
            }
            // Validate that the reply is a JSON object before storing it
            JsonParser.parseString(response.body()).getAsJsonObject();
            session.setAttribute("last_booking", response.body());
            resp.sendRedirect("confirmation.jsp");
        } catch (Exception e) {
            HttpClientHelper.forwardError(req, resp, HttpServletResponse.SC_SERVICE_UNAVAILABLE,
                    "This service is temporarily unavailable, please try again");
        }
    }
}
