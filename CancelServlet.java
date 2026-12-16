package com.medibook.servlet;

import com.google.gson.JsonObject;
import com.medibook.util.ConfigLoader;
import com.medibook.util.HttpClientHelper;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.*;
import java.io.IOException;
import java.net.http.HttpResponse;

@WebServlet("/cancel")
public class CancelServlet extends HttpServlet {
    @Override protected void doPost(HttpServletRequest req, HttpServletResponse resp) throws ServletException, IOException {
        try {
            int id = Integer.parseInt(req.getParameter("appointment_id"));
            HttpResponse<String> api = HttpClientHelper.sendPut(ConfigLoader.getAppointmentServiceUrl() + "/api/appointments/" + id + "/cancel", null);
            if (api.statusCode() != 200) { HttpClientHelper.handleApiError(req, resp, api, "Unable to cancel appointment"); return; }
            resp.sendRedirect("myappointments?cancelled=true");
        } catch (NumberFormatException e) { HttpClientHelper.forwardError(req, resp, 400, "Invalid appointment ID"); }
        catch (Exception e) { HttpClientHelper.forwardError(req, resp, 503, "This service is temporarily unavailable"); }
    }
}
