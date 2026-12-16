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
 * Step 1 of booking: shows the booking summary and the price breakdown (Billing quote)
 * before the patient confirms. Nothing is saved here.
 */
@WebServlet("/quote")
public class QuoteServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest req, HttpServletResponse resp) throws ServletException, IOException {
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

        try {
            // The slot: it must exist, belong to this doctor and still be free
            HttpResponse<String> slotResp = HttpClientHelper.sendGet(
                    ConfigLoader.getDoctorServiceUrl() + "/api/slots/" + slotId);
            if (slotResp.statusCode() != 200) {
                HttpClientHelper.handleApiError(req, resp, slotResp, "Failed to retrieve the slot");
                return;
            }
            JsonObject slot = JsonParser.parseString(slotResp.body()).getAsJsonObject();
            if (slot.get("doctor_id").getAsInt() != doctorId) {
                HttpClientHelper.forwardError(req, resp, HttpServletResponse.SC_BAD_REQUEST,
                        "This slot does not belong to the selected doctor.");
                return;
            }
            if (!"AVAILABLE".equals(slot.get("status").getAsString())) {
                HttpClientHelper.forwardError(req, resp, HttpServletResponse.SC_CONFLICT,
                        "This slot has just been booked by someone else. Please choose another slot.");
                return;
            }

            // The doctor
            HttpResponse<String> doctorResp = HttpClientHelper.sendGet(
                    ConfigLoader.getDoctorServiceUrl() + "/api/doctors/" + doctorId);
            if (doctorResp.statusCode() != 200) {
                HttpClientHelper.handleApiError(req, resp, doctorResp, "Failed to retrieve doctor details");
                return;
            }
            JsonObject doctor = JsonParser.parseString(doctorResp.body()).getAsJsonObject();

            // The price (Billing quote). JSON is built with Gson, never by hand.
            JsonObject quoteRequest = new JsonObject();
            quoteRequest.addProperty("patient_id", patientId);
            quoteRequest.addProperty("doctor_id", doctorId);
            HttpResponse<String> quoteResp = HttpClientHelper.sendPost(
                    ConfigLoader.getBillingServiceUrl() + "/api/billing/quote", quoteRequest.toString());
            if (quoteResp.statusCode() != 200) {
                HttpClientHelper.handleApiError(req, resp, quoteResp, "Failed to calculate the price");
                return;
            }
            JsonObject quote = JsonParser.parseString(quoteResp.body()).getAsJsonObject();

            req.setAttribute("doctor", doctor);
            req.setAttribute("slot", slot);
            req.setAttribute("quote", quote);
            req.getRequestDispatcher("book.jsp").forward(req, resp);
        } catch (Exception e) {
            HttpClientHelper.forwardError(req, resp, HttpServletResponse.SC_SERVICE_UNAVAILABLE,
                    "This service is temporarily unavailable, please try again");
        }
    }
}
