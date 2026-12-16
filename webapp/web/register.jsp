<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ page import="com.medibook.util.ConfigLoader" %>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title><%= ConfigLoader.getClinicName() %> - Register</title>
    <link rel="stylesheet" href="<%= request.getContextPath() %>/css/style.css">
</head>
<body>
<header class="topbar">
    <div class="topbar-inner">
        <a class="brand" href="login.jsp"><%= ConfigLoader.getClinicName() %></a>
    </div>
</header>

<main class="container narrow">
    <section class="card">
        <h2>Patient Registration</h2>
        <form action="register" method="post">
            <div class="form-group">
                <label for="name">Full Name:</label>
                <input type="text" id="name" name="name" autocomplete="name" required>
            </div>
            <div class="form-group">
                <label for="email">Email:</label>
                <input type="email" id="email" name="email" autocomplete="email" required>
            </div>
            <div class="form-group">
                <label for="phone">Phone (11 digits starting with 01):</label>
                <input type="text" id="phone" name="phone" autocomplete="tel" inputmode="numeric" required pattern="01[0-9]{9}">
            </div>
            <div class="form-group">
                <label for="password">Password (min 6 chars):</label>
                <input type="password" id="password" name="password" autocomplete="new-password" required minlength="6">
            </div>
            <div class="form-group">
                <label for="insurance_plan_code">Insurance Plan:</label>
                <select id="insurance_plan_code" name="insurance_plan_code">
                    <option value="NONE">No Insurance</option>
                    <option value="BASIC">Basic Health</option>
                    <option value="GOLD">Gold Care</option>
                    <option value="STAFF">University Staff</option>
                </select>
            </div>
            <button type="submit" class="btn btn-block">Register</button>
        </form>
        <p class="form-footer">Already registered? <a href="login.jsp">Login here</a></p>
    </section>
</main>
</body>
</html>
