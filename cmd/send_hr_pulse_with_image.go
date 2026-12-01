package main

import (
	"context"
	"database/sql"
	"encoding/json"
	"fmt"
	"log"
	"os"
	"os/exec"
	"strings"
	"time"

	_ "github.com/lib/pq"
	"github.com/nextlevelbuilder/goclaw/internal/channels/zalo/personal/protocol"
	"github.com/nextlevelbuilder/goclaw/internal/crypto"
)

func main() {
	out, err := exec.Command("docker", "exec", "goclaw-goclaw-1", "python3", "/app/workspace/odoo_cli.py", "send_daily_hr_pulse", "Ming Coffee").Output()
	if err != nil {
		log.Fatalf("odoo_cli failed: %v", err)
	}
	var resJSON struct {
		Status  string `json:"status"`
		Message string `json:"message"`
	}
	if err := json.Unmarshal(out, &resJSON); err != nil || resJSON.Message == "" {
		log.Fatalf("invalid odoo_cli output: %s", string(out))
	}

	db, err := sql.Open("postgres", "postgres://goclaw:cd7bc3ebe5d9b7aeda4af251ecdac47e@172.18.0.1:5434/goclaw?sslmode=disable")
	if err != nil {
		log.Fatalf("db open: %v", err)
	}
	defer db.Close()

	var credsJSON string
	if err := db.QueryRow("SELECT credentials FROM channel_instances WHERE name = 'zalo-ming-ai'").Scan(&credsJSON); err != nil {
		log.Fatalf("query creds: %v", err)
	}

	encKey := os.Getenv("GOCLAW_ENCRYPTION_KEY")
	if encKey != "" && strings.HasPrefix(credsJSON, "aes-gcm:") {
		plain, err := crypto.Decrypt(credsJSON, encKey)
		if err != nil {
			log.Fatalf("crypto.Decrypt failed: %v", err)
		}
		credsJSON = plain
	}

	var cred protocol.Credentials
	if err := json.Unmarshal([]byte(credsJSON), &cred); err != nil {
		log.Fatalf("unmarshal creds: %v", err)
	}

	sess := protocol.NewSession()
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()

	if err := protocol.LoginWithCredentials(ctx, sess, cred); err != nil {
		log.Fatalf("LoginWithCredentials failed: %v", err)
	}

	chatID := "6214157677241296400" // MING-Nơi chốn thứ 2
	filePath := "/var/lib/docker/volumes/goclaw_goclaw-workspace/_data/.media/hr_pulse_ming.jpg"

	upload, err := protocol.UploadImage(ctx, sess, chatID, protocol.ThreadTypeGroup, filePath)
	if err != nil {
		log.Fatalf("UploadImage failed: %v", err)
	}
	res, err := protocol.SendImage(ctx, sess, chatID, protocol.ThreadTypeGroup, upload, resJSON.Message)
	if err != nil {
		log.Fatalf("SendImage failed: %v", err)
	}
	fmt.Printf("SendImage OK to %s: %+v\n", chatID, res)
}
