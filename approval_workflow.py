"""
Handles manager approval workflow for sensitive changes.
"""

import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from config import AGENT_CONFIG


class ApprovalWorkflow:
    def __init__(self, data_path: str = "data/"):
        self.data_path = data_path
        self._load_pending()

    def _load_pending(self):
        try:
            with open(f"{self.data_path}pending_approvals.json") as f:
                self.pending = json.load(f)
        except FileNotFoundError:
            self.pending = {"pending": []}

    def _save_pending(self):
        with open(f"{self.data_path}pending_approvals.json", "w") as f:
            json.dump(self.pending, f, indent=2)

    def get_pending_for_approver(self, approver_email: str) -> List[Dict]:
        """Returns all pending approvals for a specific manager."""
        return [
            p for p in self.pending["pending"]
            if p.get("approver_email", "").lower() == approver_email.lower()
            and p.get("status") == "pending"
        ]

    def approve(self, action_id: str, approver_email: str, comments: str = "") -> Dict:
        """Approves a pending action."""
        for item in self.pending["pending"]:
            if item["action_id"] == action_id:
                if item["approver_email"].lower() != approver_email.lower():
                    return {"success": False, "error": "Not authorized to approve"}
                
                item["status"] = "approved"
                item["approved_at"] = datetime.utcnow().isoformat()
                item["approved_by"] = approver_email
                item["comments"] = comments
                self._save_pending()
                
                # Trigger execution of approved action
                return {"success": True, "action_id": action_id, "status": "approved"}
        
        return {"success": False, "error": "Action not found"}

    def reject(self, action_id: str, approver_email: str, reason: str) -> Dict:
        """Rejects a pending action."""
        for item in self.pending["pending"]:
            if item["action_id"] == action_id:
                if item["approver_email"].lower() != approver_email.lower():
                    return {"success": False, "error": "Not authorized to reject"}
                
                item["status"] = "rejected"
                item["rejected_at"] = datetime.utcnow().isoformat()
                item["rejected_by"] = approver_email
                item["rejection_reason"] = reason
                self._save_pending()
                
                return {"success": True, "action_id": action_id, "status": "rejected"}
        
        return {"success": False, "error": "Action not found"}

    def cleanup_expired(self) -> int:
        """Removes approvals that have exceeded the timeout."""
        timeout_days = AGENT_CONFIG["approval_timeout_days"]
        cutoff = datetime.utcnow() - timedelta(days=timeout_days)
        
        original_count = len(self.pending["pending"])
        self.pending["pending"] = [
            p for p in self.pending["pending"]
            if datetime.fromisoformat(p["created_at"]) > cutoff
            or p.get("status") != "pending"
        ]
        
        removed = original_count - len(self.pending["pending"])
        if removed > 0:
            self._save_pending()
        
        return removed
