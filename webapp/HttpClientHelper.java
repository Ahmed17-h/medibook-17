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
     * Forwards a request to error.jsp with an error message extracted from an API response.
     */
    public static void handleApiError(
            HttpServletRequest req,
            HttpServletResponse resp,
            HttpResponse<String> response,
            String fallbackMessage) throws ServletException, IOException {
        String msg = extractErrorMessage(response != null ? response.body() : null, fallbackMessage);
        forwardError(req, resp, msg);
    }

    /**
     * Forwards a request to error.jsp with the given error message.
     */
    public static void forwardError(
            HttpServletRequest req,
            HttpServletResponse resp,
            String message) throws ServletException, IOException {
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
