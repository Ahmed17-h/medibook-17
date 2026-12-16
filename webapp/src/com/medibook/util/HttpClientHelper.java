package com.medibook.util;

import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

/**
 * Shared HTTP client and error-handling utilities for MediBook-17 Servlets.
 */
public class HttpClientHelper {
    private static final Duration TIMEOUT = Duration.ofSeconds(3);
    private static final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(TIMEOUT)
            .build();

    public static HttpResponse<String> sendGet(String url) throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(url))
                .GET()
                .timeout(TIMEOUT)
                .build();
        return client.send(request, HttpResponse.BodyHandlers.ofString());
    }

    public static HttpResponse<String> sendPost(String url, String jsonBody) throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(url))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(jsonBody))
                .timeout(TIMEOUT)
                .build();
        return client.send(request, HttpResponse.BodyHandlers.ofString());
    }

    public static HttpResponse<String> sendPut(String url, String jsonBody) throws Exception {
        HttpRequest.Builder builder = HttpRequest.newBuilder()
                .uri(URI.create(url)).timeout(TIMEOUT);
        if (jsonBody == null) {
            builder.PUT(HttpRequest.BodyPublishers.noBody());
        } else {
            builder.header("Content-Type", "application/json")
                    .PUT(HttpRequest.BodyPublishers.ofString(jsonBody));
        }
        return client.send(builder.build(), HttpResponse.BodyHandlers.ofString());
    }

    /**
     * Extracts the unified error message from a backend JSON response, or returns fallbackMessage.
     */
    public static String extractErrorMessage(String responseBody, String fallbackMessage) {
        if (responseBody == null || responseBody.trim().isEmpty()) {
            return fallbackMessage;
        }
        try {
            JsonElement parsed = JsonParser.parseString(responseBody);
            if (parsed.isJsonObject()) {
                JsonObject root = parsed.getAsJsonObject();
                if (root.has("error") && root.get("error").isJsonObject()) {
                    JsonObject err = root.getAsJsonObject("error");
                    if (err.has("message") && err.get("message").isJsonPrimitive()) {
                        return err.get("message").getAsString();
                    }
                }
            }
        } catch (Exception ignored) {
            // Non-JSON body (e.g., HTML error); fall back cleanly.
        }
        return fallbackMessage;
    }

    /**
     * Forwards a request to error.jsp with an error message extracted from an API response,
     * preserving the upstream HTTP status code.
     */
    public static void handleApiError(
            HttpServletRequest req,
            HttpServletResponse resp,
            HttpResponse<String> response,
            String fallbackMessage) throws ServletException, IOException {
        int statusCode = response != null ? response.statusCode() : HttpServletResponse.SC_INTERNAL_SERVER_ERROR;
        String msg = extractErrorMessage(response != null ? response.body() : null, fallbackMessage);
        if (statusCode == HttpServletResponse.SC_SERVICE_UNAVAILABLE
                && !msg.toLowerCase(java.util.Locale.ROOT).contains("this service is temporarily unavailable")) {
            msg = "This service is temporarily unavailable. " + msg;
        }
        forwardError(req, resp, statusCode, msg);
    }

    /**
     * Forwards a request to error.jsp with the given error message (HTTP 500 default).
     */
    public static void forwardError(
            HttpServletRequest req,
            HttpServletResponse resp,
            String message) throws ServletException, IOException {
        forwardError(req, resp, HttpServletResponse.SC_INTERNAL_SERVER_ERROR, message);
    }

    /**
     * Forwards a request to error.jsp with the given HTTP status code and error message.
     */
    public static void forwardError(
            HttpServletRequest req,
            HttpServletResponse resp,
            int statusCode,
            String message) throws ServletException, IOException {
        resp.setStatus(statusCode);
        req.setAttribute("errorMessage", message);
        req.getRequestDispatcher("error.jsp").forward(req, resp);
    }

    /**
     * Escapes HTML special characters for safe JSP rendering.
     */
    public static String escapeHtml(String value) {
        if (value == null) {
            return "";
        }
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&#39;");
    }
}
