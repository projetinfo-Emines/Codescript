package ma.um6p.attendance

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.launch
import ma.um6p.attendance.network.LoginRequest
import ma.um6p.attendance.network.NetworkClient

// Design tokens matching Figma
val Um6pTerracotta = Color(0xFFC84620)
val Um6pDarkText = Color(0xFF111827)
val Um6pMutedText = Color(0xFF6B7280)
val Um6pBorderLight = Color(0xFFE5E7EB)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                Surface(
                    modifier = Modifier.fillMaxSize(),
                    color = Color.White
                ) {
                    LoginScreen()
                }
            }
        }
    }
}

@Composable
fun LoginScreen() {
    var identifiant by remember { mutableStateOf("securite") }
    var password by remember { mutableStateOf("um6p2026!") }
    var obscurePassword by remember { mutableStateOf(true) }
    var isLoading by remember { mutableStateOf(false) }
    var errorMessage by remember { mutableStateOf<String?>(null) }
    val scope = rememberCoroutineScope()

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(horizontal = 24.dp, vertical = 20.dp),
        horizontalAlignment = Alignment.Start
    ) {
        Spacer(modifier = Modifier.height(20.dp))

        // Official UM6P Logo Badge
        Column(
            modifier = Modifier.fillMaxWidth(),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Box(
                modifier = Modifier
                    .background(Um6pTerracotta, RoundedCornerShape(6.dp))
                    .padding(horizontal = 14.dp, vertical = 6.dp)
            ) {
                Text(
                    text = "UM6P",
                    color = Color.White,
                    fontWeight = FontWeight.ExtraBold,
                    fontSize = 18.sp,
                    letterSpacing = 2.sp
                )
            }
            Spacer(modifier = Modifier.height(4.dp))
            Text(
                text = "UNIVERSITY MOHAMMED VI POLYTECHNIC",
                color = Um6pMutedText,
                fontSize = 9.sp,
                fontWeight = FontWeight.Bold,
                letterSpacing = 1.sp
            )
        }

        Spacer(modifier = Modifier.height(48.dp))

        // "ESPACE SÉCURISÉ"
        Text(
            text = "ESPACE SÉCURISÉ",
            color = Um6pTerracotta,
            fontWeight = FontWeight.ExtraBold,
            fontSize = 12.sp,
            letterSpacing = 1.2.sp
        )

        Spacer(modifier = Modifier.height(8.dp))

        // Title
        Text(
            text = "Connexion\nAdministrateur",
            color = Um6pDarkText,
            fontWeight = FontWeight.ExtraBold,
            fontSize = 32.sp,
            lineHeight = 36.sp
        )

        Spacer(modifier = Modifier.height(8.dp))

        Text(
            text = "Entrez vos identifiants institutionnels",
            color = Um6pMutedText,
            fontSize = 14.sp
        )

        Spacer(modifier = Modifier.height(32.dp))

        // Identifiant
        Text(
            text = "Identifiant",
            color = Um6pMutedText,
            fontSize = 12.sp,
            fontWeight = FontWeight.SemiBold
        )
        Spacer(modifier = Modifier.height(6.dp))
        OutlinedTextField(
            value = identifiant,
            onValueChange = { identifiant = it },
            placeholder = { Text("Identifiant") },
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            colors = OutlinedTextFieldDefaults.colors(
                unfocusedBorderColor = Um6pBorderLight,
                focusedBorderColor = Um6pTerracotta
            )
        )

        Spacer(modifier = Modifier.height(18.dp))

        // Password
        Text(
            text = "Mot de passe",
            color = Um6pMutedText,
            fontSize = 12.sp,
            fontWeight = FontWeight.SemiBold
        )
        Spacer(modifier = Modifier.height(6.dp))
        OutlinedTextField(
            value = password,
            onValueChange = { password = it },
            placeholder = { Text("••••••••••") },
            visualTransformation = if (obscurePassword) PasswordVisualTransformation() else VisualTransformation.None,
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            colors = OutlinedTextFieldDefaults.colors(
                unfocusedBorderColor = Um6pBorderLight,
                focusedBorderColor = Um6pTerracotta
            )
        )

        Spacer(modifier = Modifier.height(8.dp))

        Text(
            text = "Mot de passe oublié ?",
            color = Um6pMutedText,
            fontSize = 13.sp,
            modifier = Modifier.align(Alignment.End)
        )

        Spacer(modifier = Modifier.height(24.dp))

        // Submit Button
        Button(
            onClick = {
                scope.launch {
                    isLoading = true
                    try {
                        val resp = NetworkClient.apiService.login(LoginRequest(identifiant, password))
                        if (resp.isSuccessful && resp.body() != null) {
                            NetworkClient.authInterceptor.setToken(resp.body()!!.access_token)
                        } else {
                            errorMessage = "Identifiant ou mot de passe incorrect"
                        }
                    } catch (e: Exception) {
                        errorMessage = e.localizedMessage
                    } finally {
                        isLoading = false
                    }
                }
            },
            modifier = Modifier
                .fillMaxWidth()
                .height(54.dp),
            shape = RoundedCornerShape(16.dp),
            colors = ButtonDefaults.buttonColors(containerColor = Um6pTerracotta),
            enabled = !isLoading
        ) {
            if (isLoading) {
                CircularProgressIndicator(color = Color.White, modifier = Modifier.size(24.dp))
            } else {
                Text(
                    text = "Se connecter",
                    fontSize = 16.sp,
                    fontWeight = FontWeight.Bold,
                    color = Color.White
                )
            }
        }

        errorMessage?.let {
            Spacer(modifier = Modifier.height(12.dp))
            Text(text = it, color = Color.Red, fontSize = 12.sp)
        }
    }
}
