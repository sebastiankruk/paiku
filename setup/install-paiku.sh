#!/bin/sh
# Copyright (C) 2026 Sebastian Ryszard Kruk (dev@kruk.me)
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published
# by the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program. If not, see <https://www.gnu.org/licenses/>.
if [ -f .paiku.installed ];
then
  echo "Paiku requirements already initialized";
else
  echo "Installing paiku requirements";

  if [ `uname -s` = 'Darwin' ];
  then
    xcode-select --install
    brew install readline pkg-config libffi openssl postgresql@14 nvm babel webpack curl XQuartz zip sqlite3 coreutils

  elif [ `lsb_release -si 2>/dev/null` = 'Ubuntu' ];
  then
    sudo apt install pkg-config openssl readline-common curl libffi-dev postgresql-14 openbabel webpack python3.12 python3.12-venv python3.12-dev zip sqlite3 coreutils

    # nvm
    curl https://raw.githubusercontent.com/creationix/nvm/master/install.sh | bash 
    
    if [ -x ~/.zshrc ];
    then
      export SHCONFIG=~/.zshrc
    else 
      export SHCONFIG=~/.bashrc
    fi
    echo 'export NVM_DIR="$HOME/.nvm"' >> $SHCONFIG
    echo '[ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh"' >> $SHCONFIG  # This loads nvm
    echo '[ -s "$NVM_DIR/bash_completion" ] && . "$NVM_DIR/bash_completion"' >> $SHCONFIG   # This loads nvm bash_completion
    echo '[ -s "$NVM_DIR/bash_completion.d/nvm" ] && . "$NVM_DIR/bash_completion.d/nvm"' >> $SHCONFIG   # This loads nvm bash_completion
    . $SHCONFIG

    # 3.12 is not in the default Ubuntu archive on older releases, so the PPA that carries
    # it is added first. setup/install-paiku-env.sh checks for it afterwards and says the
    # same thing if it is still missing, so the two cannot disagree about what is needed.
    if ! command -v python3.12 >/dev/null 2>&1;
    then
      echo "Installing Python 3.12 from the deadsnakes PPA"

      sudo apt install software-properties-common -y
      sudo add-apt-repository ppa:deadsnakes/ppa -y
      sudo apt update
      sudo apt install python3.12 python3.12-venv python3.12-dev -y
    fi

  else
    echo "Unrecognized system - only macOS and Ubuntu are currently supported"
    exit 2
  fi

  pip3 install --upgrade setuptools pip

  touch .paiku.installed
fi
